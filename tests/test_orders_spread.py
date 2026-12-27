"""Small rational experiments by exhaustive independent enumeration."""
from fractions import Fraction as Q
from itertools import product
import unittest

from tools.orders_spread import WEIGHTS, Score, capacity, chances, integrate, multiply, pretty, signs


def oracle(x, y, offset=0):
    """One branch for each binary vector, using Fraction at every step."""
    masses = [Q(), Q(), Q()]
    inputs = list(x) + [(-w, p) for w, p in y]
    for sample in product((False, True), repeat=len(inputs)):
        probability, value = Q(1), offset
        for (weight, p), hit in zip(inputs, sample):
            probability *= p if hit else 1-p
            value += hit*weight
        masses[0 if value > 0 else 1 if value == 0 else 2] += probability
    return tuple(masses)


def score(rows, offset=0):
    value = Score(offset)
    for weight, p in rows:
        value.observe(weight, p)
    return value


class ConditionalSigns(unittest.TestCase):
    def test_constants_and_tiny_nonzero_probabilities(self):
        self.assertEqual(chances(Score(), Score()), (0, 1, 0))
        self.assertEqual(chances(Score(2), Score(1)), (1, 0, 0))
        self.assertEqual(chances(Score(), Score(1)), (0, 0, 1))
        x = Q(1, 10**55)
        self.assertEqual(chances(score([(2, x)]), Score(1)), (x, 0, 1-x))
        self.assertIn("e-", pretty(x))
        self.assertIn("1-", pretty(1-x))

    def test_repeated_weights_and_zeros(self):
        p = Q(1, 2)
        series = multiply(3, {p: 5})
        self.assertEqual(series.coeff, (1, 5, 10, 10, 5, 1))
        left = [(3, p)]*4
        right = [(3, p)]*2
        self.assertEqual(chances(score(left), score(right)), oracle(left, right))

    def test_macro_enrollment(self):
        a = [(w, Q(k+1, 6)) for k, w in enumerate(WEIGHTS)]
        b = [(w, Q(k, 6)) for k, w in enumerate(WEIGHTS)]
        for x in (-WEIGHTS[0], 0, WEIGHTS[3], 1):
            self.assertEqual(chances(score(a, x), score(b)), oracle(a, b, x))

    def test_colliding_integer_totals(self):
        rows = [(1, Q(1, 2)), (2, Q(1, 3)), (3, Q(1, 6)), (1, Q(2, 3))]
        polys = [multiply(w, {p: 1}) for w, p in rows]
        for side in product((0, 1), repeat=4):
            self.assertEqual(integrate(-3, polys, side), oracle(rows, [], -3))

    def test_within_and_across_order_coupling(self):
        a = Score(whole=[1, 1, 0, 1, 0, 0])
        b = Score(whole=a.whole[:])
        a.observe(1, Q(1, 2))
        b.observe(1, Q(1, 2))
        self.assertEqual(signs(a, b), (0, 1, 0))
        self.assertEqual(chances(a, b), (Q(1, 4), Q(1, 2), Q(1, 4)))
        paired = Score()
        paired.include(a)
        paired.include(b)
        self.assertEqual(paired.mean, 1)
        self.assertEqual(paired.variance, Q(1, 2))
        self.assertEqual(paired.whole, [2, 2, 0, 2, 0, 0])

    def test_unsafe_dimensions_and_bad_probabilities(self):
        factors = {k: {Q(1, 2): 100000} for k in WEIGHTS}
        _, bound, longest, _ = capacity(factors)
        self.assertGreater(bound, 128 << 20)
        self.assertGreater(longest, 400000)
        a = Score(uncertain=factors)
        with self.assertRaises(ArithmeticError):
            chances(a, Score())
        for p in (-1, 2):
            with self.assertRaises(ValueError):
                a.observe(1, p)
        with self.assertRaises(ValueError):
            multiply(1, {Q(1): 3})
