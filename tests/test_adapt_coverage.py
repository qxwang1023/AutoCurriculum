"""Audit the behavior filter and count unvisited successes separately."""
from fractions import Fraction
from unittest import TestCase

from autocurriculum.adapt.coverage import summarize, support
from autocurriculum.adapt.filtering import estimate


class CoverageTests(TestCase):
    def test_burn_threshold_and_coast_evidence(self):
        trials = {(15, -4, 8): [10, 3, 0, 0, 6, 0, 0, 0, 4, 0, 0, 0],
                  (15, -4, 9): [7, 1, 0, 0, 12, 2, 0, 0, 6, 2, 0, 0]}
        self.assertEqual(estimate(trials, {}, dict(percent=50, mode="burn"))["cuts"], [[15, -4, 9]])
        self.assertEqual(estimate(trials, {}, dict(percent=51, mode="burn"))["cuts"], [])
        trials[15, -4, 8][1] = 0
        self.assertEqual(estimate(trials, {}, dict(percent=30, mode="burn"))["cuts"], [])
        with self.assertRaises(ValueError):
            estimate(trials, {}, dict(percent=1000, mode="burn"))

    def test_missing_is_not_a_greedy_tie(self):
        self.assertEqual([support(i) for i in (0, 1, 2, 3, 4, 7)],
                         ["unvisited", "strict", "strict", "tie", "strict", "tie"])
        masks = [[1]*n for n in (107, 89, 71, 53, 35)]
        masks[4][1:3] = [0, 7]
        bits = ["1"*len(g) for g in masks]
        rate, totals = summarize(dict(curve=[dict(bits=bits)]), masks)
        self.assertEqual(rate, 1-Fraction(2, 175))
        self.assertEqual(totals["tie_success"], 1)
        self.assertEqual(totals["unvisited_success"], 1)
        self.assertEqual(totals["strict_success"], 353)
