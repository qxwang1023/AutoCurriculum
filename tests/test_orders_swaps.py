"""Combinatorial checks independent of student data."""
from itertools import product
import unittest

from tools.orders_swaps import (CYCLE, EDGES, FULL, POSSIBLE, Summary, classify, first,
                                 swap, switches, timing)
from tools.orders_reference import actions, play


class AdjacentOrders(unittest.TestCase):
    def test_legal_rows_exhaustive(self):
        self.assertEqual(len(set(CYCLE)), 6)
        self.assertEqual(FULL, 65535)
        n = 0
        for i, (a, b) in enumerate(EDGES):
            self.assertEqual(sum(x != y for x, y in zip(a, b)), 2)
            for fuel in range(25):
                for mask in range(2 << min(2, fuel)):
                    def pick(order):
                        return next(int(x) for x in order if int(x) <= fuel
                                    and (not mask or (1 << int(x)) & mask))
                    self.assertEqual(swap(i, mask, fuel), pick(a) != pick(b))
                    n += 1
        self.assertEqual(n, 1140)

    def test_affordability_and_bad_input(self):
        self.assertFalse(swap(2, 0, 2))
        self.assertTrue(swap(2, 0, 1))
        self.assertFalse(swap(2, 0, 0))
        self.assertTrue(swap(2, 3, 2))
        for args in ((-1, 0, 2), (3, True, 2), (3, -1, 1), (6, 0, 2), (4, 0, -1),
                     (5, 7, 1), (0, 6, 0), (2, 8, 2), (1, 5, 1)):
            with self.assertRaises((ValueError, RuntimeError)):
                swap(*args)

    def test_cycle_profiles(self):
        counts = {0: 0, 2: 0, 4: 0, 6: 0}
        only_top = 0
        for bits in product((0, 1), repeat=6):
            n, lower = switches(bits)
            counts[n] += 1
            only_top += not lower
            values = list(zip(CYCLE, bits))
            self.assertEqual(lower, any(u[0] == v[0] and a != b
                                        for u, a in values for v, b in values))
        self.assertEqual(counts, {0: 2, 2: 30, 4: 30, 6: 2})
        self.assertEqual(only_top, 8)

    def test_interactions(self):
        effects = {"000": 0, "001": 1, "010": -1, "011": 0,
                   "100": -1, "101": 0, "110": -2, "111": -1}
        for bits in product((0, 1), repeat=4):
            kind, value = classify(bits)
            self.assertEqual(value, (1-2*bits[0])*effects[kind])
            self.assertEqual(classify(tuple(1-x for x in bits)), (kind, -value))

    def test_loss_relative_to_first_difference(self):
        fixtures = ((2, 2), (3, 3), (3, None), (7, 3), (None, None))
        self.assertEqual(tuple(timing(x, y, 3) for x, y in fixtures), POSSIBLE)
        with self.assertRaises((ValueError, RuntimeError)):
            timing(2, 3, 3)

    def test_full_path(self):
        key = lambda h, v, f: (h, v, f)
        point = (15, -4, 8)
        a = play(point, {}, key, 20, actions("both", "012"))
        b = play(point, {}, key, 20, actions("both", "021"))
        c = play(point, {}, key, 20, actions("both", "102"))
        self.assertIsNone(first(point, a, b))
        self.assertEqual(first(point, a, c), (1, point, 0, 0, 1))
        summary = Summary()
        summary.rates[0] = 1
        with self.assertRaises((ValueError, RuntimeError)):
            summary.verify()
