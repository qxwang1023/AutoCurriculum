"""Check necessary-action certificates, including unavailable actions and common suffixes."""
from fractions import Fraction as Q
from itertools import product
import unittest

from tools.orders_pressure import (ACTIONS, MODES, PRIORITIES, STATES, choices, constraint,
                                   intersection, physical, probability)


class GeometricPressure(unittest.TestCase):
    def test_two_forced_sequences(self):
        physical()
        for z, h in enumerate((14, 15)):
            safe = []
            for duration in (3, 4, 5):
                for seq in product(range(3), repeat=duration):
                    if sum(seq) != duration+3:
                        continue
                    if h-4*duration+sum((duration-i)*(a-1) for i, a in enumerate(seq)) == 0:
                        safe.append(seq)
            self.assertEqual(safe, [ACTIONS[z]])
        self.assertEqual(STATES[0][1][0], STATES[1][1][0])
        self.assertNotEqual(STATES[0][1], STATES[1][1])
        self.assertEqual(STATES[0][2:], STATES[1][2:])

    def test_zero_frame(self):
        for seq in ACTIONS:
            self.assertEqual(probability([0]*5, seq), Q(1, 243))
            self.assertTrue(all(constraint([0]*5, seq, *rule)[0] for rule in MODES))

    def test_single_ambiguous_opening(self):
        for tag in (0, 7):
            rows = [tag, 4, 4, 4, 4]
            self.assertEqual(probability(rows, ACTIONS[1]), Q(1, 3))
            outcomes = [constraint(rows, ACTIONS[1], "both", order) for order in PRIORITIES]
            self.assertEqual(sum(t is None for t, _ in outcomes), 2)
            self.assertEqual(outcomes[-1], (1, "empty" if tag == 0 else "tie"))
        self.assertEqual(constraint([6], [0], "both", "012"), (1, "excluded"))
        self.assertEqual(constraint([1], [2], "both", "210"), (1, "strict"))
        self.assertEqual(probability([6], [0]), 0)
        with self.assertRaises(ValueError):
            choices(8)

    def test_shared_suffix_drawn_independently(self):
        rows = [[2, 2, 6, 4, 4], [1, 4, 6, 4, 4]]
        q = [probability(tags, actions) for tags, actions in zip(rows, ACTIONS)]
        self.assertEqual(intersection(*q, True), (Q(1, 2), Q(1, 2), Q(1, 4), Q(1, 4)))
        vectors = [[constraint(tags, actions, "both", o)[0] is None for tags, actions in zip(rows, ACTIONS)]
                   for o in PRIORITIES]
        self.assertEqual(Q(sum(all(x) for x in vectors), 6), Q(1, 2))
