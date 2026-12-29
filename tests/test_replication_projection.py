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
from tools.replication_projection import (EVENTS, MASS, PERSON, PLACES, ROW, SELECT, SIZES, calculate,
                                          transitions, unpack)


class ProjectionTests(TestCase):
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
