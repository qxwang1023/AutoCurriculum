"""Exhaustive small-sample references for discrete supports and sign counts."""
from collections import Counter
from itertools import product
from math import ceil
from unittest import TestCase

from autocurriculum.orders.inputs import Unknown
from autocurriculum.retention.uncertainty import coefficient_distribution, distribution, win_mass


def guard():
    return None


class ExactTests(TestCase):
    def check(self, values, bound):
        n = len(values)
        reference = sorted(map(sum, product(values, repeat=n)))
        unit, error, masses = coefficient_distribution(values, guard, bound)
        ordered = list(masses)
        self.assertLessEqual(len(ordered), bound+1)
        if error == 0:
            self.assertEqual(dict(ordered), Counter(reference))
        else:
            approximate = [k for k, m in ordered for _ in range(m)]
            self.assertTrue(all(a <= x <= a+error for x, a in zip(reference, approximate, strict=True)))
        result = distribution(values, [reference[0],reference[-1]], guard, bound)
        self.assertEqual(result["unit"], unit)
        low, high = map(int, result["nonpositive"])
        self.assertLessEqual(low, sum(x <= 0 for x in reference))
        self.assertGreaterEqual(high, sum(x <= 0 for x in reference))
        for point, rank in zip(result["quantiles"], (1, 39), strict=True):
            target = ceil(rank*n**n/40)-1
            self.assertLessEqual(point["low"], reference[target])
            self.assertGreaterEqual(point["high"], reference[target])
            self.assertLessEqual(int(point["before"]), target)
            self.assertGreater(int(point["through"]), target)
            delta = point["sampled"]-reference[target]
            self.assertLessEqual(point["difference"][0], delta)
            self.assertGreaterEqual(point["difference"][1], delta)

    def test_negative_values_shared_offsets_and_duplicate_signs(self):
        for values in ([-4], [-3, -3], [1, 1, 1], [-5, 1, 1, 4], [0, 4, 4, 8, 12],
                       [-7930, -453, -118, 91, 50887], [-4, -1, -1, 0, 2, 4]):
            for limit in (1, 8, 400, 160000):
                with self.subTest(values=values, limit=limit):
                    self.check(values, limit)

    def test_no_digit_carries_when_total_mass_is_a_power_of_two(self):
        for n in (2, 4, 8, 16, 32):
            out = distribution([0]*n, [0, 0], guard)
            self.assertEqual(out["nonpositive"], [str(n**n)]*2)
            self.assertEqual(out["support"], 1)

    def test_binomial_mass_by_ordered_draws(self):
        for n in range(1, 6):
            for wins in range(n+1):
                successes = [sum(k < wins for k in sample) for sample in product(range(n), repeat=n)]
                for cutoff in range(1, n+1):
                    self.assertEqual(win_mass(n, wins, cutoff),
                                     [str(sum(x >= cutoff for x in successes)), str(n**n)])

    def test_invalid_dimensions_do_not_change_resolution(self):
        for values, limit in (([], 10), ([1.0], 10), ([1], 0), ([1]*37, 10)):
            with self.assertRaises(Unknown):
                coefficient_distribution(values, guard, limit)
