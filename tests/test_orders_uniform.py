"""Small finite-horizon examples with exhaustive rational path weights."""
from fractions import Fraction
from itertools import product
import unittest

from autocurriculum.orders.flight import ORDERS, TABLES, fly
from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.uniform import DEN, Value
from tools.orders_resample import enumerate_bootstrap
from tools.orders_uniform_verify import forward


def enumerate_paths(rows, start, left):
    stack = [(start, left, Fraction(1))]
    probability = Fraction()
    mass = Fraction()
    while stack:
        (h, v, f), left, p = stack.pop()
        tag = rows.get((h, v, f))
        viable = [j for j in range(3) if j <= f and (tag is None or tag >> j & 1)]
        for a in viable:
            y, speed = h + v + a - 1, v + a - 1
            amount = p / len(viable)
            if y <= 0 or y > 40 or left == 1:
                mass += amount
                if y <= 0 and speed >= -1:
                    probability += amount
            else:
                stack.append(((y, speed, f - a), left - 1, amount))
    if mass != 1:
        raise AssertionError("missing probability")
    return probability


class StochasticChecks(unittest.TestCase):
    def test_empty_table_is_not_an_order_mixture(self):
        p = Policy(lambda h, v, f: f, {})
        s = (2, 0, 2)
        every = [fly(p, s, TABLES["both", order]).landed for order in ORDERS]
        self.assertFalse(any(every))
        self.assertEqual(enumerate_paths({}, s, 24), Fraction(11, 36))
        self.assertEqual(Fraction(Value(p, lambda: None)(s), DEN), Fraction(11, 36))

    def test_domain_and_time(self):
        v = Value(Policy(lambda h, v, f: f, {}), lambda: None)
        for k in (0, -1, 25, False, 1.1):
            with self.assertRaises(ValueError):
                v((2, 0, 2), k)
        self.assertEqual(v((2, 0, 2), 1), 0)
        self.assertGreater(v((2, 0, 2), 2), 0)
        self.assertEqual(v((1, 0, 0), 1), 6)
        self.assertEqual(v((1, -2, 2), 1), 2)
        self.assertEqual(v((1, -2, 1), 1), 0)

    def test_no_cache_across_students_or_frames(self):
        def fn(h, v, f):
            return f
        s = (1, -2, 2)
        a = Value(Policy(fn, {s: 4}), lambda: None)
        b = Value(Policy(fn, {s: 1}), lambda: None)
        self.assertEqual(a(s), DEN)
        self.assertEqual(b(s), 0)
        self.assertIsNot(a.cache, b.cache)

    def test_complete_path_tree_ties_and_failures(self):
        for first, second in product(range(8), repeat=2):
            rows = {s: m for s, m in [((2, 0, 2), first), ((1, -1, 2), second)] if m}
            fast = Value(Policy(lambda h, v, f: f, rows), lambda: None)
            for s in ((2, 0, 2), (1, -1, 2), (40, 1, 2), (1, -4, 2), (1, -1, 1)):
                for n in range(1, 6):
                    exact = enumerate_paths(rows, s, n)
                    self.assertEqual(Fraction(fast(s, n), 6**n), exact)
                    self.assertEqual(forward(s, lambda *p: rows.get(p, 0), lambda: None, n)[0], exact)

    def test_finite_bootstrap_cdf(self):
        for sample in ([0, 1, 2], [1, 1, 1], [0, 0, -3, -4, 1], [-10, 0, 1, 9, 8]):
            n = len(sample)
            values = sorted(sum(row) for row in product(sample, repeat=n))
            self.assertEqual(enumerate_bootstrap(sample, lambda: None),
                             [values[(len(values)*rank-1)//240] for rank in (1, 239)])
