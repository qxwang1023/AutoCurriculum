"""Exact arithmetic, admission boundaries and practice weights for the NH study."""
from fractions import Fraction
from math import nextafter
import unittest

from autocurriculum.codec import ROOT, read_json
from autocurriculum.replication.enrollment import Invalid, PLAN, WIDTHS
from autocurriculum.replication.practice import Gate, matching
from autocurriculum.replication.statistics import (
    DEN, PERSON, WEIGHTS, individual, resample, signs, split_counts, verdict,
)
from autocurriculum.retention.statistics import decision


class StatisticsTests(unittest.TestCase):
    def test_each_bucket_one_fifth_even_with_unequal_counts(self):
        self.assertEqual(PERSON, 6271133575)
        for j, width in enumerate(WIDTHS):
            counts = [(n*int(k == j), 0) for k, n in enumerate(WIDTHS)]
            self.assertEqual(individual(counts), (PERSON//5, 0, PERSON//5))
            counts[j] = (width-1, width)
            self.assertEqual(individual(counts)[2], -WEIGHTS[j])
        self.assertEqual(signs([1, -1, 0, 1]), [2, 1, 1])
        people = [[(n, n) for n in WIDTHS] for _ in range(20)]
        people[0][4] = (35, 34)
        people[1][0] = (106, 107)
        row = split_counts(people)
        self.assertEqual(row["signs"], [1, 18, 1])
        self.assertEqual(Fraction(row["delta"], PERSON),
                         Fraction(1, 5*35) - Fraction(1, 5*107))
        for malformed in (people[:-1], people+[people[0]]):
            with self.assertRaises(Invalid):
                split_counts(malformed)

    def test_invalid_counts_are_unknown(self):
        for invalid in (-1, 36, None, False, 0.0):
            with self.assertRaises(Invalid):
                individual([(0, 0)]*4+[(0, invalid)])

    def test_signs_intervals_and_decision_compatibility(self):
        cases = [
            ([1, 2], [27, 2, 7], True, "gain", "replicated"),
            ([1, 2], [26, 2, 8], True, "unresolved", "mean_only_no_replication"),
            ([0, 2], [35, 0, 1], True, "unresolved", "inconclusive"),
            ([-1, 1], [27, 0, 9], True, "unresolved", "inconclusive"),
            ([-2, 0], [1, 1, 34], True, "unresolved", "inconclusive"),
            ([-2, -1], [9, 0, 27], True, "loss", "opposite_direction"),
            ([-2, -1], [9, 1, 26], True, "unresolved", "negative_mean_only"),
            ([1, 2], [36, 0, 0], False, "unresolved", "inadequate_control"),
        ]
        for interval, wtl, gate, old, reason in cases:
            self.assertEqual(verdict(interval, wtl, gate), (old, reason))
            self.assertEqual(decision(interval, wtl, gate, 27), old)
        for invalid in ([27, 0, 8], [37, -1, 0], [True, 0, 35]):
            with self.assertRaises(Invalid):
                verdict([1, 2], invalid, True)

    def test_reproduces_032_integer_bootstrap(self):
        spec = read_json(ROOT / PLAN)["primary"]["resampling"]
        old = read_json(ROOT / "report/retention.json")["summary"]["primary"]
        result = resample(old["split"], spec, lambda: None)
        self.assertEqual(result["interval"], [3726845096, 9065591264])
        self.assertEqual(result["interval"], old["interval"])
        self.assertEqual(old["denominator"], DEN)
        self.assertEqual(Fraction(old["delta"], DEN), Fraction(133, 95400))
        self.assertEqual(signs(old["split"]), [27, 2, 7])
        with self.assertRaises(Invalid):
            resample(old["split"][1:], spec, lambda: None)
        with self.assertRaisesRegex(Invalid, "draw sequence"):
            resample(old["split"], dict(spec, draws=2), lambda: None)

    def test_every_exposure_boundary_is_inclusive(self):
        limits = read_json(ROOT / PLAN)["match"]
        values = [0.03, 0.015, 0.03, 0.015, 0.97, 0.03]
        self.assertTrue(Gate(*values).passes(limits))
        self.assertTrue(Gate(*values[:4]).passes(limits))
        for i in range(6):
            over = values[:]
            over[i] = nextafter(over[i], 0 if i == 4 else 1)
            self.assertFalse(Gate(*over).passes(limits))
        for invalid in (None, -0.125, float("nan"), float("inf"), 2.):
            with self.assertRaises(Invalid):
                Gate(invalid, *values[1:])

    def test_mean_of_shares_not_share_of_totals(self):
        def inputs(seed, label, x):
            info = dict(seed=seed, method=label, draws=[x]*20, paid=[[400]*5]*20)
            if label == "peer":
                info["peer"] = dict(overlap=1., task_tv=0., padded=0, unused=0)
            return info
        # Two distinct draw counts but equal representation per student.
        a = [inputs(i, "live", [100, 0, 0, 0, 0] if i < 10 else [0, 200, 0, 0, 0])
             for i in range(20)]
        b = [inputs(i, "peer", [100, 100, 0, 0, 0]) for i in range(20)]
        gate, result = matching(a, b, read_json(ROOT / PLAN)["match"])
        self.assertTrue(result["adequate"])
        self.assertEqual(gate.values(), (0., 0., 0., 0., 1., 0.))
        with self.assertRaises(Invalid):
            matching(a, b[::-1], read_json(ROOT / PLAN)["match"])


if __name__ == "__main__":
    unittest.main()
