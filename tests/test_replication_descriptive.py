"""Control calculations for time, exposure, pairing and deletion weights."""
from collections import Counter
from fractions import Fraction
from itertools import product
from random import Random
from types import SimpleNamespace
import unittest

from autocurriculum.replication.aggregates import contrast, ranking
from autocurriculum.replication.blocks import Location, reduce_split
from autocurriculum.replication.enrollment import ARMS, Invalid, NAMES, WIDTHS
from autocurriculum.replication.omissions import concentration, drop_dyad, drop_one, drop_split
from autocurriculum.replication.patterns import (
    EVENTS, FULL_HISTORY, N, curve, history, integrate, positions, sequence,
)
from autocurriculum.replication.statistics import DEN, PERSON, SPLIT, WEIGHTS
from autocurriculum.replication.teaching import course, distance, exchanges, profile
from autocurriculum.retention.timeline import timeline, trapezoid


def guard():
    pass


def encoded(values):
    return sum(2**i for i, bit in enumerate(values) if bit)


def matrix(overrides):
    frame = [65535]*355
    rows = [frame]*20
    last = list(frame)
    for j, word in overrides.items():
        last[j] = word
    return [*rows, last]


class DescriptiveTests(unittest.TestCase):
    def test_display_separates_lesson_and_step_shares_from_frozen_success(self):
        profiles = {k: {} for k in ARMS}
        blocks = []
        for j, name in enumerate(NAMES):
            for k in ARMS:
                profiles[k][name] = [dict(seed=j*20+r, method=k,
                                          draws=[[1+r%2, 2, 0, 0, 0]]*20,
                                          paid=[[500, 1500, 0, 0, 0]]*20) for r in range(20)]
            # One student per split passes every bucket from frame 1 onward.
            hist = {k: [{key: [0]+[n]*20 for key in ("J", "S")} for n in WIDTHS] for k in ARMS}
            blocks.append(SimpleNamespace(name=name, buckets=hist))
        levels = [0]+[36*PERSON]*20
        analysis = {"curves": [{key: dict(a=q, b=q) for key in ("J", "S")} for q in levels]}
        evidence = {"pooled": {k: dict(windows=[0]*20, gaps=[0]*5) for k in ("draw", "step")}}
        data = course(profiles, blocks, analysis, evidence, guard)
        for record in data.values():
            self.assertEqual(record["J"][0], [0]*5)
            self.assertEqual(record["S"][20], [36*x for x in WIDTHS])
            self.assertEqual(record["draw"][0][0], float(Fraction(5, 12)))
            self.assertEqual(record["step"][-1], [.25, .75, 0., 0., 0.])
        blocks[0].buckets["live"][1]["J"][1] -= 1
        with self.assertRaisesRegex(Invalid, "bucket and all-start histories"):
            course(profiles, blocks, analysis, evidence, guard)

    def test_history_matches_reference(self):
        rng = Random(95)
        examples = [list(prefix)+[prefix[-1]]*13 for prefix in product((0, 1), repeat=8)]
        examples.extend([[rng.randrange(2) for _ in range(N)] for _ in range(128)])
        for path in examples:
            old = timeline(path)
            observed = history(encoded(path))
            self.assertEqual(observed.durable, N if old.durable is None else old.durable)
            self.assertEqual(observed.first, N if old.first is None else old.first)
            self.assertEqual(observed.events[:4], old.events)
            self.assertEqual(observed.suffix, encoded(old.retained))
            self.assertEqual(observed.area_j, 40*trapezoid(old.hits))
            self.assertEqual(observed.area_s, 40*trapezoid(old.retained))
            self.assertEqual(tuple(positions(observed.recoveries)), old.recoveries)
            self.assertEqual(tuple(positions(observed.losses)), old.losses)

    def test_failures_stay_in_denominator(self):
        data = curve(Counter({0: 1, 1: 3, 5: 7, FULL_HISTORY: 9}))
        self.assertEqual(data["total"], 20)
        self.assertEqual(data["J"][:4], [19, 9, 16, 9])
        self.assertEqual(data["S"], [9]*21)
        self.assertEqual([data["events"][key] for key in EVENTS], [19, 10, 7, 7, 1, 11, 3, 7])
        self.assertEqual(data["area_S"], 360)
        self.assertEqual(integrate(data["J"]), 360+10+14)
        self.assertEqual(data["first"][-1], 1)
        self.assertEqual(data["durable"][-1], 11)
        for missing in (None, -1, 1 << N, True):
            with self.assertRaises(Invalid):
                history(missing)
        for values in ([1]*20, [0]*20+[-1], [0]*20+[65536], [1]*20+[False]):
            with self.assertRaises(Invalid):
                sequence(values)

    def test_paired_split_and_witness_preferences(self):
        groups = [[(b, i, 0) for i in range(n)] for b, n in enumerate(WIDTHS)]
        original = matrix({})
        scores = [(matrix({320: 1}), matrix({0: 0, 1: 1})), *[(original, original)]*19]
        row = reduce_split("Z", groups, list(range(20)), scores, ARMS, guard)
        self.assertEqual(row.examples["live"]["index"], 1)
        self.assertTrue(row.examples["live"]["common_012"])
        self.assertEqual(row.examples["peer"]["bucket"], 5)
        self.assertEqual(row.delta("final"), 2*WEIGHTS[0] - WEIGHTS[4])
        self.assertEqual(row.raw_overlap["J"][-1], 7097)
        self.assertEqual(row.raw_overlap["J"][0], 7100)
        self.assertEqual(row.raw_overlap["S"][0], 7097)
        self.assertEqual(row.people[0]["live"]["worst"], PERSON-5*WEIGHTS[4])
        self.assertEqual(row.people[0]["peer"]["decline"], 2*WEIGHTS[0])
        self.assertEqual(row.people[1]["live"]["first_three"], 0)
        self.assertEqual(row.people[1]["peer"]["area_S"], PERSON*40)
        self.assertEqual(row.margins["live"][20].joint["empty"], SPLIT-WEIGHTS[4])
        self.assertEqual(row.margins["live"][20].lanes[0], SPLIT)
        self.assertEqual(row.margins["peer"][20].lanes[0], SPLIT-WEIGHTS[0])
        self.assertEqual(row.delta("area_S"), row.delta("final")*40)
        with self.assertRaises(Invalid):
            reduce_split("Z", groups, list(range(20)), scores[:-1], ARMS, guard)

    def test_whole_unit_omissions(self):
        d = [0]*34+[60, -15]
        dropped = drop_split(d, 34, DEN)
        self.assertEqual(Fraction(*dropped["value"]), Fraction(-15, 35*SPLIT))
        self.assertEqual(dropped["signs"], [0, 34, 1])
        # Omit both learners in a pair. Eighteen others divide the affected split.
        test = drop_dyad(d, 34, 42, DEN)
        direct = (Fraction(-15, SPLIT)+Fraction(60-42, 18*PERSON))/36
        self.assertEqual(Fraction(*test["value"]), direct)
        self.assertEqual(test["signs"], [1, 34, 1])
        self.assertEqual(drop_dyad(d, 34, 60, DEN)["signs"], [0, 35, 1])

    def test_drop_every_occurrence_within_bucket(self):
        w = WEIGHTS[4]
        names = ["S"+str(i) for i in range(36)]
        totals = [[0]*5 for _ in names]
        totals[1][4], totals[33][4] = 2, -3
        point = (1, 0, 2)
        copies = [(1, Location(point, 4, final=2)), (33, Location(point, 4, final=-4))]
        values = [row[4]*w for row in totals]
        deleted = drop_one(values, names, copies, totals, "final")
        self.assertEqual(deleted["changed"], ["S1", "S33"])
        self.assertEqual(deleted["signs"], [1, 35, 0])
        self.assertEqual(deleted["contribution"], -2*w)
        self.assertEqual(Fraction(*deleted["value"]), Fraction(1, 34*100*36))
        with self.assertRaises(Invalid):
            drop_one(values, names, copies+copies[:1], totals, "final")

    def test_signed_concentration_and_exact_ranks(self):
        result = concentration(list(enumerate([4, 4, -6, 0, 5, 0, 5, 0])))
        self.assertEqual(result["signs"], [4, 3, 1])
        self.assertEqual(result["total"], 12)
        self.assertEqual(result["positive"]["half"], 2)
        self.assertEqual(result["positive"]["leaders"][0], (4, 5))
        self.assertEqual(ranking([7, 7, 3, -1, 0, 2]), [1, 1, 3, 6, 5, 4])
        with self.assertRaises(Invalid):
            contrast([1]*36, [0]*36, shared=[1]*36)

    def test_use_individual_rates_and_ordered_donors(self):
        a = {"draws": [[4, 0, 0, 0, 0]]*20, "seed": 1, "tape": "A"}
        b = {"draws": [[0, 1, 0, 0, 0]]*20, "seed": 2, "tape": "B"}
        left = profile([a, b], "draws", guard)
        self.assertEqual(left[0][0], Fraction(1, 2))
        self.assertEqual(left[-1][1], Fraction(1, 2))
        self.assertEqual(distance(left, profile([a, a], "draws", guard)), (Fraction(1, 2),)*2)
        first = dict(b, peer=dict(donor=2, source="B", draws=20, donor_draws=20, task_tv=0.,
                                  common_steps=40000, tail_steps=0, padded=0, unused=0, overlap=1.))
        other = dict(a, peer=dict(first["peer"], donor=1, source="A", draws=80, donor_draws=80))
        self.assertEqual(exchanges([a, b], [first, other], guard), (1, 0))
        with self.assertRaises(Invalid):
            exchanges([a, b], [other, first], guard)


if __name__ == "__main__":
    unittest.main()
