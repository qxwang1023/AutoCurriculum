"""Influence checks must preserve pairing and recover the registered estimates."""
from copy import deepcopy
from statistics import fmean
import unittest

from autocurriculum.breakdown import paired_areas
from autocurriculum.metrics import paired


def row(seed, middle, end):
    return {"seed": seed, "steps": [0, 2, 8], "by_bucket": [[0]*5, middle, end]}


class Decomposition(unittest.TestCase):
    def setUp(self):
        low = [0]*5
        self.left = [row(5, low, [1]*5), row(2, [1, 0, 1, 0, 1], low), row(9, low, low)]
        self.right = [row(9, [1]*5, low), row(5, low, low), row(2, low, low)]
        self.stats = paired({2: .3, 5: .375, 9: 0}, {2: 0, 5: 0, 9: .5}, draws=20)

    def test_bucket_area_with_nonuniform_clock_and_unsorted_seeds(self):
        effect = paired_areas(self.left, self.right, self.stats)
        rows = effect["rows"]
        self.assertEqual([r["seed"] for r in rows], [2, 5, 9])
        self.assertEqual(rows[0]["buckets"], [.5, 0., .5, 0., .5])
        self.assertEqual(rows[1]["buckets"], [.375]*5)
        self.assertEqual(rows[2]["buckets"], [-.5]*5)
        self.assertAlmostEqual(fmean(effect["buckets"]), self.stats["mean"])

    def test_influence_does_not_discard_outliers(self):
        before = deepcopy(self.stats)
        effect = paired_areas(self.left, self.right, self.stats)
        self.assertEqual(self.stats, before)
        self.assertAlmostEqual(effect["median"], .3)
        self.assertAlmostEqual(effect["low"], -.1)
        self.assertAlmostEqual(effect["high"], .3375)
        self.assertAlmostEqual(effect["rows"][0]["without"], -.0625)

    def test_reject_missing_duplicate_or_misaligned_evidence(self):
        for right in (self.right[:-1], self.right + [self.right[0]]):
            with self.assertRaisesRegex(ValueError, "paired seeds"):
                paired_areas(self.left, right, self.stats)
        self.left[0]["steps"][1] = 3
        with self.assertRaisesRegex(ValueError, "clock"):
            paired_areas(self.left, self.right, self.stats)

    def test_detect_inconsistent_macro_areas(self):
        self.stats["diffs"][0] = .29
        with self.assertRaisesRegex(ValueError, "bucket areas"):
            paired_areas(self.left, self.right, self.stats)
