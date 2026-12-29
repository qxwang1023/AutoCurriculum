"""Independent time series and selection checks using synthetic reports only."""
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from itertools import product
from random import Random
from unittest import TestCase

from autocurriculum.codec import canonical
from autocurriculum.replication.blocks import student
from autocurriculum.replication.patterns import curve, history, sequence
from tools.replication_observer import Footprints, Selections, row_key, states
from tools.replication_projection import (CELLS, EVENTS, MASS, PERSON, PLACES, ROW, SELECT, SIZES, calculate,
                                          compare_cells, implied_curves, implied_live, paired_cells,
                                          transitions, unpack)


class ProjectionTests(TestCase):
    def test_identical_live_arm_required_across_controls(self):
        record = dict(a=72, b=36, delta=36, denominator=144, split=[1]*36)
        panel = dict(curves=[dict(J=record, S=record)]*21,
                     areas={k: dict(a=2880, b=1440, delta=1440, denominator=5760, split=[40]*36)
                            for k in ("J","S")})
        panel["buckets"] = [dict(early=record, final=record, area_J=panel["areas"]["J"],
                                  area_S=panel["areas"]["S"])]*5
        def observations(n):
            return dict(J=[n]*21, S=[n]*21, buckets={k: [[n]*5]*21 for k in ("J", "S")})
        actual = implied_curves(panel, [{"live": observations(2), "peer": observations(1)}]*36,
                                ("live", "peer"))
        expected = implied_curves(panel, [{"clock": observations(1)}]*36, ("clock",))
        self.assertEqual(actual, expected)
        self.assertEqual(actual[:36], [2]*36)
        self.assertEqual(actual[-36:], [80]*36)
        swapped = dict(record, split=[0, 2]+[1]*34)
        with self.assertRaisesRegex(ValueError, "different live"):
            implied_live(swapped, [1]*36, [2]*36)
        self.assertNotEqual(implied_live(swapped, [1]*36), implied_live(record, [1]*36))
        with self.assertRaisesRegex(ValueError, "incomplete comparator"):
            implied_live(record, [1]*35)

    def test_equal_margins_can_hide_opposite_positions(self):
        hit = 0xf801
        left = ROW.pack(hit, hit-1, *([0]*353))
        right = ROW.pack(0, hit, *([0]*353))
        w = MASS[0]
        separate = paired_cells(left*21, right*21)
        self.assertEqual([separate["raw", k] for k in CELLS], [353, 1, 1, 0])
        self.assertEqual([separate["S", 0, k] for k in CELLS], [PERSON-2*w, w, w, 0])
        same = paired_cells(left*21, left*21)
        self.assertEqual([same["raw", k] for k in CELLS], [354, 0, 0, 1])
        self.assertEqual([same["J", 20, k] for k in CELLS], [PERSON-w, 0, 0, w])
        changes = paired_cells(left*21, left*19+right+left)
        self.assertEqual(changes["J", 2, "both"], w)
        self.assertEqual(changes["S", 2, "both"], 0)
        self.assertEqual(changes["S", 2, "a_only"], w)
        self.assertEqual(changes["S", 19, "b_only"], 0)
        report = dict(unweighted_counts=dict(zip(CELLS, (354, 0, 0, 1))), curves=[], areas={})
        for t in range(21):
            report["curves"].append({m: {k: changes[m,t,k] for k in CELLS} for m in ("J","S")})
        # Weight 1 at each end and 2 at the nineteen inner checkpoints.
        report["areas"] = {"J": dict(zip(CELLS, (40*PERSON-42*w, 2*w, 2*w, 38*w))),
                           "S": dict(zip(CELLS, (40*PERSON-40*w, 39*w, 0, w)))}
        compare_cells(changes, report)
        report["curves"][2]["J"].update(a_only=w, b_only=w, both=0, neither=PERSON-2*w)
        with self.assertRaisesRegex(ValueError, "paired history"):
            compare_cells(changes, report)
        with self.assertRaisesRegex(ValueError, "paired checkpoint"):
            paired_cells(left*20, right*21)

    def test_loss_then_recovery_on_every_boundary_of_a_short_history(self):
        for small in product(range(2), repeat=8):
            for row in (small+(1,)*13, (1,)*13+small, (0,)*6+small+(0,)*7):
                onset, start, flags = transitions(bytes(row))
                old = history(sum(1 << j for j, passed in enumerate(row) if passed))
                self.assertEqual((onset, start, flags), (old.first, old.durable, old.events))
        for wrong in (bytes(20), bytes(22), bytes(20)+b"\2"):
            with self.assertRaises(ValueError):
                transitions(wrong)

    def test_mixed_table_reproduces_every_student_field(self):
        draw = Random(190)
        self.assertEqual((len(MASS), sum(MASS)), (355, PERSON))
        for mode in ("random", "empty", "always", "late"):
            frames = []
            for tick in range(21):
                if mode == "random":
                    row = [draw.getrandbits(16) | (0xf801 if draw.random() > 0.26 else 0) for _ in MASS]
                else:
                    row = [65535 if mode == "always" or mode == "late" and tick >= 18 else 0]*355
                frames.append(row)
            body = b"".join(ROW.pack(*r) for r in frames)
            events, times = Counter(), Counter()
            values, orders, final = calculate(body, "live", events, times)
            grouped = [Counter() for _ in SIZES]
            whole = Counter()
            for (b, _), words, w in zip(PLACES, zip(*frames, strict=True), MASS, strict=True):
                label = sequence(words)
                grouped[b][label] += 1
                whole[label] += w
            previous = student(grouped)
            first = previous.pop("first_three")
            previous["first_three_steps"] = "unattained" if first is None else str(2000*first)
            self.assertEqual(values, previous)
            self.assertEqual(final, [x & 0xf801 for x in frames[-1]])
            for b, group in enumerate(grouped):
                summary = curve(group)
                for k in EVENTS:
                    self.assertEqual(events["live", k, b], summary["events"][k])
            actual = curve(whole)
            for field in ("losses", "recoveries", "first", "durable"):
                for j, count in enumerate(actual[field]):
                    self.assertEqual(times["live", field, j], count)
            for step, expected in ((6000, frames[3]), (40000, frames[-1])):
                for i, mask in enumerate(SELECT):
                    truth = sum(w for x, w in zip(expected, MASS, strict=True) if x | mask == x)
                    self.assertEqual(orders[step][i], truth)

    def test_pipe_requires_complete_agreement_and_identity(self):
        headers = []
        stream = bytes(21*ROW.size)
        text = b64encode(stream).decode("ascii")
        digest = sha256()
        seeds = list(range(20))
        for seed in seeds:
            headers.append([seed, "clock", text, 3])
            digest.update(canonical(["test", seed, "clock"]))
            digest.update(stream)

        def consume(value):
            return unpack(dict(name="test", digest=value, observations=headers),
                          "test", ("clock",), seeds)

        self.assertEqual(len(consume(digest.hexdigest())), 20)
        with self.assertRaisesRegex(ValueError, "different observations"):
            consume("0"*64)
        headers[-1][3] = 355
        with self.assertRaisesRegex(ValueError, "wrong split"):
            consume(digest.hexdigest())
        headers.pop()
        with self.assertRaises(ValueError):
            consume(digest.hexdigest())

    def test_paid_decisions_only_and_observed_key_collisions(self):
        grid = [[(1, 0, 8)]]
        history = [[0, 0, "0", "soft"]]
        steps, exact = states(history, grid)
        self.assertEqual((steps, exact), (1, {(1, 0, 8)}))
        self.assertEqual(row_key((1, 0, 8)), (1, 0, 5))
        self.assertEqual(row_key((9, 0, 4)), (9, 0, 4))
        self.assertEqual(row_key((8, 0, 4)), (8, 0, 5))
        seen = Footprints()
        log = dict(seed=1, method="live", records=history*40000, steps=40000,
                   snapshots=[dict(step=40000, q=[[1, 0, 5, 0., 1., 0.]])])
        seen.add(log, grid)
        with self.assertRaisesRegex(ValueError, "repeated"):
            seen.add(log, grid)
        self.assertEqual(seen.kinds(1, "live", ((1, 0, 8), (1, 0, 9), (2, 0, 8))),
                         ["exact", "alias", "absent"])
        log["snapshots"][-1]["q"][0][2] = 4
        with self.assertRaisesRegex(ValueError, "paid visits"):
            seen.add(log, grid)
        with self.assertRaisesRegex(ValueError, "continuation"):
            states([[0, 0, "00", "soft"]], grid)
        steps, exact = states([[0, 0, "2", ""]], grid)
        self.assertEqual((steps, exact), (1, {(1, 0, 8)}))

    def test_priority_and_strict_first_miss_with_both_arms(self):
        points = [(1, 0, 1), (1, 0, 2), (2, 0, 2)]
        places = [(0, 0), (0, 1), (1, 0)]
        first = Selections(points)
        first.member("A", 1, 3, points, places, [[False, True, True], [True, False, True]],
                     [[0, 0xf801, 0xf801], [0xf801, 0, 0xf801]], [0, 1])
        self.assertEqual(first.unique_arm, "live")
        self.assertEqual(first.best["unique_failure"][1]["index"], 0)
        first.member("A", 2, 4, points, places, [[True, True, False], [False, False, True]],
                     [[0xf801, 0xf801, 1], [0x0800, 1, 0xf801]], [None, None])
        self.assertEqual(first.best["prior_1"][1]["seed"], 3)
        self.assertEqual(first.best["prior_3"][1]["seed"], 4)
        self.assertEqual(first.best["peer_only"][1]["seed"], 4)
        self.assertEqual(first.best["live_only"][1]["index"], 1)
        self.assertTrue(first.regional["A"]["live"][1]["common_012"])
