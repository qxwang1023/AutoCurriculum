"""Exhaustive finite checks for the repeated-coordinate omission certificate."""
from fractions import Fraction as Q
from itertools import combinations, product
from math import comb
import unittest

from tools.orders_certificate import certify
from tools.orders_coordinates import Bounds, Optimum, recount, search


class CoordinateSensitivity(unittest.TestCase):
    def verify(self, grid, k):
        all_points = {key for bucket in grid.values() for key in bucket}
        values = {subset: recount(grid, subset)[0] for subset in combinations(sorted(all_points), k)}
        bound = Bounds(grid, k)
        coarse = Bounds(grid, k, coarse=True)
        n, low, witness = bound.size()
        optimum = Optimum()
        list(search(bound, optimum, stride=3))
        best = min(values.values())
        self.assertLessEqual(low, best)
        self.assertGreaterEqual(witness, best)
        self.assertGreaterEqual(n, sum(x < witness for x in values.values()))
        self.assertEqual(Q(bound.initial-optimum.loss, bound.unit), best)
        self.assertEqual(recount(grid, optimum.witness)[0], best)
        self.assertEqual(optimum.cut+optimum.visited, comb(len(all_points), k))
        list(certify(grid, k, optimum.witness, best, stride=2, verbose=False))
        for subset, value in values.items():
            mapped = [bound.order.index(x) for x in subset]
            self.assertEqual(Q(bound.initial-bound.loss(mapped), bound.unit), value)
            coarse_mapped = [coarse.order.index(x) for x in subset]
            self.assertEqual(Q(coarse.initial-coarse.loss(coarse_mapped), coarse.unit), value)

    def test_shared_starts_and_mixed_buckets(self):
        grid = {("A", 1): {1: -5, 2: 0, 3: -1, 4: 1},
                ("B", 1): {1: 6, 2: -4, 5: -3, 6: -2},
                ("A", 2): {7: 1, 8: -1, 9: 1, 10: 0, 11: 2}}
        for k in range(1, 4):
            self.verify(grid, k)

    def test_all_ternary_margins(self):
        for values in product((-1, 0, 1), repeat=4):
            left = dict(enumerate(values))
            right = dict(zip((0, 1, 4, 5), reversed(values)))
            grid = {("A", 0): left, ("B", 0): right}
            self.verify(grid, 2)

    def test_invalid_certificate(self):
        grid = {("A", 0): {0: -2, 1: -1, 2: 0, 3: 3}}
        with self.assertRaises(ValueError):
            list(certify(grid, 1, (0,), Q(2, 3), verbose=False))
        with self.assertRaises(ValueError):
            list(certify(grid, 1, (3,), Q(-2, 3), verbose=False))
        for k in (0, 4, 5):
            with self.assertRaises(ValueError):
                Bounds(grid, k)

    def test_repeated_zeros_must_still_renormalize(self):
        grid = {("A", 0): {0: 1, 1: 0, 2: 0}, ("B", 0): {0: -1, 1: 0, 3: 0}}
        self.assertEqual(recount(grid, [2]), (Q(1, 6), (1, 0, 1), 1))
        self.assertEqual(recount(grid, [1]), (Q(), (1, 0, 1), 2))
        with self.assertRaises(ValueError):
            recount(grid, [1, 1])
        with self.assertRaises(ValueError):
            recount(grid, [0, 1, 2])
