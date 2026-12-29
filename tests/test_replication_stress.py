"""Brute-force checks of the post hoc reciprocal-pair arithmetic."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import lcm
from unittest import TestCase

from tools.replication_endpoint import FULL, UNIT, WIDTHS, fractions
from tools.replication_stress import (DEN, SCALE, breadth, check_subsets, draw_floor,
                                      envelope, frontier, positions)


def possibilities(row):
    """List all retained subsets without sorting or using the envelope."""
    n = len(row)
    return [(n-m, Fraction(sum(kept), m)) for m in range(1, n+1)
            for kept in combinations(row, m)]


class StressTests(TestCase):
    def test_exact_cells_and_weighting(self):
        self.assertEqual(DEN, FULL*SCALE)
        self.assertEqual(SCALE*10, lcm(*range(1, 11)))
        data = bytearray([x for width in WIDTHS for x in (width, width)]*20)
        data[9] -= 1
        data[10] -= 1
        data[12] -= 1
        data[13] -= 1
        contrasts = positions(data)
        self.assertEqual(contrasts, [UNIT//3500, -UNIT//10700]+[0]*18)
        self.assertEqual(fractions(data)[2], Fraction(sum(contrasts), UNIT))
        with self.assertRaises(ValueError):
            positions(data[:-1])
        data[9] = 36
        with self.assertRaises(ValueError):
            positions(data)

    def test_all_subsets_and_deterministic_ties(self):
        for row in product((-2, 0, 3), repeat=4):
            curve, order = envelope(row)
            check_subsets(row, curve, order)
            for cost, value in enumerate(curve):
                low = min(v for k, v in possibilities(row) if k == cost)
                self.assertEqual(low*12, value)
        self.assertEqual(envelope((0, 5, 5, -2))[1], (2, 3, 1, 4))
        with self.assertRaises(ValueError):
            check_subsets([1, -1], (0, -2), (2, 1))
        for invalid in ([], [True], [1.1]):
            with self.assertRaises(ValueError):
                envelope(invalid)

    def test_each_cost_and_win_threshold_against_joint_exhaustion(self):
        groups = ((0, 4, -1), (1, -2, 6), (2, 3, 2), (3, -3, 0))
        curves = [envelope(row)[0] for row in groups]
        direct = list(product(*map(possibilities, groups)))
        choices = [(sum(k for k, _ in kept), sum(v for _, v in kept), sum(v > 0 for _, v in kept))
                   for kept in direct]
        for k, (total, indices) in enumerate(frontier(curves, lambda: None)):
            self.assertEqual(total, min(v for cost, v, _ in choices if cost == k)*6)
            self.assertEqual(sum(indices), k)
            self.assertEqual(sum(c[i] for c, i in zip(curves, indices, strict=True)), total)
        for target in range(1, 5):
            plan = breadth(curves, target)
            costs = [k for k, _, wins in choices if wins < target]
            if costs:
                self.assertEqual(sum(plan), min(costs))
                self.assertLess(sum(c[i] > 0 for c, i in zip(curves, plan, strict=True)), target)
            else:
                self.assertIsNone(plan)

    def test_ties_count_as_nonwins_and_cheapest_split_breaks_ties(self):
        curves = ((9, 0, -3), (7, 0, 0), (3, 1, -8), (0, -4, -7))
        self.assertEqual(breadth(curves, 3), (1, 0, 0, 0))
        self.assertEqual(breadth(curves, 2), (1, 1, 0, 0))
        self.assertEqual(breadth(curves, 1), (1, 1, 2, 0))
        self.assertIsNone(breadth(((2, 1),), 1))

    def test_resampling_pays_once_per_distinct_pair(self):
        groups = ((6, 2, -3), (7, 0, -1), (1, -1, 1))
        curves = [envelope(row)[0] for row in groups]
        direct = [(sum(k for k, _ in subset), tuple(int(v*6) for _, v in subset))
                  for subset in product(*map(possibilities, groups))]
        draws = list(product(range(3), repeat=3))
        for cap in range(7):
            candidates = [vec for cost, vec in direct if cost <= cap]
            bounds = [draw_floor(curves, Counter(idx), cap) for idx in draws]
            sums = [[sum(values[j] for j in idx) for idx in draws] for values in candidates]
            self.assertEqual(bounds, [min(xs) for xs in zip(*sums, strict=True)])
            for row in sums:
                self.assertTrue(all(a <= b for a, b in zip(sorted(bounds), sorted(row), strict=True)))

    def test_a_negative_draw_bound_need_not_be_attainable(self):
        curves = [(4, -1)]*3
        draws = [Counter({j: 3}) for j in range(3)]
        lower = [draw_floor(curves, counts, 1) for counts in draws]
        self.assertLess(sorted(lower)[1], 0)
        for choice in product((0, 1), repeat=3):
            if sum(choice) <= 1:
                fixed = [3*curve[k] for curve, k in zip(curves, choice, strict=True)]
                self.assertGreater(sorted(fixed)[1], 0)
