"""Keep categories of paired starts mutually exclusive."""
import unittest
from itertools import product

from tools.orders_pairs import (Census, Flight, RATE, TYPES, SIGNS, category, pattern)


class PairedResponses(unittest.TestCase):
    def test_six_support_classes(self):
        failure = Flight((0,)*6, 0, False)
        choice = Flight((1,)*6, RATE, True)
        stochastic = Flight((0,)*6, RATE//4, True)
        sensitive = Flight((1, 1, 0, 0, 0, 0), RATE//3, True)
        cases = [(failure, failure), (choice, failure), (choice, stochastic),
                 (sensitive, failure), (choice, sensitive), (sensitive, sensitive)]
        self.assertEqual(tuple(category(a, b) for a, b in cases), TYPES)
        cell = Census()
        for a, b in cases:
            cell.put(None, a, b, 1)
        self.assertEqual(cell.controls["move_together"], 1)
        self.assertEqual(cell.rows["always_tied"], 2)
        self.assertEqual(cell.sums["total", 6], 11*RATE//4)
        self.assertEqual([cell.sums["total", j] for j in range(6)], [3]*6)

    def test_reversals_need_both_arms(self):
        signatures = set()
        for v in product((0, 1), repeat=6):
            for w in product((0, 1), repeat=6):
                signs = [x-y for x, y in zip(v, w)]
                tag = pattern(signs)
                signatures.add(tag)
                if tag == "both_directions":
                    self.assertEqual(set(v), {0, 1})
                    self.assertEqual(set(w), {0, 1})
        self.assertEqual(signatures, set(SIGNS))
