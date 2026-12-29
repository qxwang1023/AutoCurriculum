"""Exhaustive short laws for the independent empirical-quantile reader."""
from collections import Counter
from itertools import product
from unittest import TestCase

from tools.replication_law import cumulative, powers, votes


def ignore():
    pass


class ResamplingTests(TestCase):
    def test_exact_coefficients_include_missing_cells(self):
        for labels in ([0], [0, 0, 0], [0, 2, 3], [0, 0, 2, 5], [0, 1, 1, 4, 5]):
            with self.subTest(labels=labels):
                n = len(labels)
                frequencies = Counter(sum(t) for t in product(labels, repeat=n))
                actual = powers(Counter(labels), n, ignore)
                self.assertEqual(actual, [frequencies[j] for j in range(n*max(labels)+1)])

    def test_every_ordered_sum_and_vote_count(self):
        for labels in ([0], [1, -5, 3], [-1, -1, 0, 2], [9, 8, 6, 0, -6]):
            n = len(labels)
            draws = list(product(labels, repeat=n))
            observed = sorted(map(sum, draws))
            for cutoff in range(1, n+1):
                count = sum(sum(x > 0 for x in row) >= cutoff for row in draws)
                self.assertEqual(votes(labels, cutoff), [str(count), str(n**n)])
            for bound in (1, 7, 160000):
                actual = cumulative(labels, [2, 17], ignore, cap=bound)
                self.assertEqual(int(actual["total"]), len(observed))
                for target, row in zip((1, 39), actual["quantiles"], strict=True):
                    rank = (target*n**n+39)//40
                    self.assertLess(int(row["before"]), rank)
                    self.assertGreaterEqual(int(row["through"]), rank)
                    self.assertLessEqual(row["low"], observed[rank-1])
                    self.assertGreaterEqual(row["high"], observed[rank-1])
                    self.assertEqual(row["difference"], [row["sampled"]-row["high"],
                                                         row["sampled"]-row["low"]])
                a, b = map(int, actual["nonpositive"])
                self.assertLessEqual(a, sum(x <= 0 for x in observed))
                self.assertGreaterEqual(b, sum(x <= 0 for x in observed))
                if bound == 160000:
                    self.assertTrue(actual["exact"])
                    self.assertEqual(a, b)

    def test_unambiguous_full_panel_and_negative_limits(self):
        data = cumulative([-7]*36, [-252]*2, ignore)
        self.assertTrue(data["exact"])
        self.assertEqual(data["nonpositive"], [str(36**36)]*2)
        self.assertEqual(data["support"], 1)
        self.assertEqual(votes([1]*27+[0]*9, 27)[1], str(36**36))
        self.assertEqual(votes([-1]*36, 27)[0], "0")

    def test_missing_constant_invalid_counts_and_stop(self):
        with self.assertRaises(ValueError):
            powers({1: 2}, 2, ignore)
        with self.assertRaises(ValueError):
            powers({0: 1, 4: 1}, 3, ignore)
        with self.assertRaises(ValueError):
            cumulative([False, 3], [2, 7], ignore)

        def stop():
            raise InterruptedError("stop")
        with self.assertRaises(InterruptedError):
            powers({0: 1, 4: 1}, 2, stop)
