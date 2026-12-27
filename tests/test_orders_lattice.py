"""Tiny empirical laws can be compared against all ordered resamples."""
from collections import Counter
from itertools import product
import unittest

from autocurriculum.orders.lattice import cutpoints, mass


class ExactMarginals(unittest.TestCase):
    def check_law(self, xs):
        n = len(xs)
        raw = Counter(map(sum, product(xs, repeat=n)))
        support, _ = mass(xs, lambda: None)
        self.assertEqual(support, sorted(raw.items()))
        ordered = sorted(raw.elements())
        self.assertEqual(cutpoints(support, n**n),
                         [ordered[(k*n**n-1)//240] for k in (1, 239)])

    def test_center_and_duplicate_values(self):
        self.check_law([11, -13, 2, -13, 9, 7])
        self.check_law([0, 0, 0])
        self.check_law([-13, 9])
        self.check_law([0, 1, 2, 3])  # 4**4 = 256 needs a second byte.
        self.check_law([1212, 0, 1212, 4848])

    def test_no_interlane_carry(self):
        support, _ = mass([-3]*36, lambda: None)
        self.assertEqual(support, [(-108, 36**36)])
        self.assertEqual(cutpoints(support, 36**36), [-108, -108])

    def test_inverse_at_jumps(self):
        self.assertEqual(cutpoints([(-1, 1), (0, 238), (1, 1)], 240), [-1, 0])

    def test_refuse_unbounded_grid_or_incomplete_mass(self):
        with self.assertRaises(ValueError):
            mass([1, 0, 123456789], lambda: None)
        with self.assertRaises(ValueError):
            cutpoints([(0, 1)], 100)
