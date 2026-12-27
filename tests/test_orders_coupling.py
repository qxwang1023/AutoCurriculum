"""Matched streams on synthetic, exhaustive small choice sets and score supports."""
from collections import Counter
from fractions import Fraction as F
from itertools import permutations, product
import unittest

from tools.orders_coupling import (Contrast, access, coefficients, dual, exact, flow,
                                    joint_choices, scan)
from tools.orders_spread import chances


class MatchedChoices(unittest.TestCase):
    def test_every_pair_of_choice_sets(self):
        sets = [tuple(i for i in range(3) if m & (1 << i)) for m in range(1, 8)]
        for a, b in product(sets, repeat=2):
            pairs = Counter(tuple(next(x for x in order if x in options) for options in (a, b))
                            for order in permutations(range(3)))
            self.assertEqual(dict(joint_choices(a, b)), {k:F(n, 6) for k, n in pairs.items()})
            self.assertEqual(dict(joint_choices((3,), b)), {(3, x): F(1, len(b)) for x in b})

    def test_rows_and_end_conditions(self):
        start = (2, -1, 2)
        for series in (bytes(21), bytes([8])*21, bytes([7])*20):
            with self.assertRaises(ValueError):
                access({start:series}, lambda *s:s)(start)
        void = access({}, lambda *s:s)
        self.assertEqual(void(start), 0)
        self.assertEqual(flow((1, 0, 1), void, void), (F(1), F(1), F(1)))
        self.assertEqual(flow((1, 0, 2), void, void), (F(2,3),)*3)
        self.assertEqual(flow((1, 0, 2), void, lambda s:1), (F(2,3), F(1), F(2,3)))
        self.assertEqual(dual((1, 0, 2), lambda s:1, void), (F(1), F(2,3), F(2,3)))
        self.assertEqual(flow((40, 2, 2), void, void), (0, 0, 0))
        self.assertEqual(dual((1, 0, 24), lambda s:2, lambda s:1), (0, 1, 0))

    def test_independent_dynamics(self):
        policies = (lambda s:0, lambda s:1, lambda s:3 if s[2] else 0,
                    lambda s:6 if s[2] >= 2 else 1)
        for origin in product(range(1, 4), range(-2, 2), range(4)):
            for a, b in product(policies, repeat=2):
                self.assertEqual(flow(origin, a, b), dual(origin, a, b))

    def test_bernoulli_bounds(self):
        self.assertEqual(coefficients(F(1, 2), F(1, 2), 0), (-1, (1, 0, 1)))
        self.assertEqual(coefficients(F(1, 2), F(1, 2), F(1, 2)), (0, (1,)))
        self.assertEqual(coefficients(F(3, 4), F(1, 4), F(1, 8)), (-1, (1, 2, 5)))
        for triple in [(1, 0, 1), (1, 1, 0), (-1, 0, 0), (F(1, 2), F(1, 4), F(1, 3))]:
            with self.assertRaises(ValueError):
                coefficients(*triple)

    def test_exact_small_laws(self):
        half = F(1, 2)
        rows = [(4, 1, 1, 1), (4, 1, 0, 0), (2, 0, half, 0), (3, F(1, 3), 1, F(1, 3)),
                (3, half, half, half), (2, half, half, 0), (3, half, F(2, 3), F(1, 3)),
                (5, half, F(1, 4), F(1, 4)), (2, half, half, half)]
        item = Contrast()
        for weight, p, q, c in rows:
            p, q, c = map(F, (p, q, c))
            item.cells.append((weight, p, q, c))
            item.a.observe(weight, p)
            item.b.observe(weight, q)
            self.assertEqual(exact(item, False), chances(item.a, item.b))
            counts = Counter({0:F(1)})
            for w, u, v, common in item.cells:
                next_counts = Counter()
                for base, mass in counts.items():
                    for z, chance in [(-w, v-common), (0, 1-u-v+2*common), (w, u-common)]:
                        next_counts[base+z] += chance*mass
                counts = next_counts
            oracle = (sum(n for k, n in counts.items() if k>0), counts[0],
                      sum(n for k, n in counts.items() if k<0))
            self.assertEqual(exact(item, True), oracle)

    def test_ties_with_repeated_sum(self):
        first = [(-2, 2), (-2, 1), (0, 2), (1, 1)]
        second = [(-1, 2), (1, 2), (2, 1), (2, 4)]
        result = scan(0, first, second, 54, lambda: None)
        oracle = Counter()
        for (a, n), (b, m) in product(first, second):
            oracle[(a+b > 0)-(a+b < 0)] += n*m
        self.assertEqual(result, tuple(F(oracle[k], 54) for k in (1, 0, -1)))


if __name__ == "__main__":
    unittest.main()
