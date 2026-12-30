"""Exploratory reweighting ranges, with ties and unattainable zero included."""

from fractions import Fraction as F
from itertools import product
from random import Random
import unittest

from tools import altitude_mixtures as m


class Ranges(unittest.TestCase):
    def test_median_bound_by_enumeration(self):
        rng = Random(3411)
        for n in range(1, 8):
            for r in (F(0), F(1, 4), F(1)):
                shapes = [z for z in product((-1, 0, 1), repeat=n) if not sum(z)]
                for _ in range(3):
                    a = [rng.randrange(-2, 3) for _ in range(n)]
                    totals = [sum((1+r*k)*v for k, v in zip(z, a))/n for z in shapes]
                    self.assertEqual(min(totals), m.mean(a)-r*m.spread(a))
                    self.assertEqual(max(totals), m.mean(a)+r*m.spread(a))
                    self.assertEqual(m.spread(a), m.spread(list(reversed(a))))

    def test_two_sensitivities_differ(self):
        groups = [[0, F(1, 2)] for _ in range(4)]+[[-1, 0]]
        result = m.describe(groups)
        self.assertEqual(result, dict(
            design=F(1, 10), uniform=F(1, 10), other_four=F(1, 4), fifth=F(-1, 2), fifth_zero=F(1, 3),
            within_slope=F(3, 10), within_zero=F(1, 3), within_min=F(-1, 5), within_max=F(2, 5)))
        flat = m.describe([[m.mean(g)] for g in groups])
        self.assertIsNone(flat["within_zero"])
        self.assertEqual(flat["fifth_zero"], result["fifth_zero"])
        self.assertEqual(flat["design"], flat["within_max"])
        self.assertNotEqual(m.describe(groups[:-1]+[[-1, 0, 0]])["uniform"], F(1, 10))

    def test_boundaries_are_not_sign_reversals(self):
        for sign in (1, -1):
            a = m.describe([[0, sign]]*5)
            self.assertIsNone(a["fifth_zero"])
            self.assertEqual(a["within_zero"], F(1))
            self.assertEqual((a["within_min"], a["within_max"]), tuple(sorted((0, sign))))
            b = m.describe([[sign]]*4+[[0]])
            self.assertEqual(b["fifth_zero"], F(1))
            self.assertIsNone(b["within_zero"])
            self.assertEqual(m.describe([[0]]*4+[[sign]])["fifth_zero"], F(0))
        for val in ([[0]]*5, [[-1, 1]]*5):
            result = m.describe(val)
            self.assertEqual(result["fifth_zero"], "all")
            self.assertEqual(result["within_zero"], F(0))
        for val in ([], [[0]]*4, [[0]]*4+[[]], [[2]]*5):
            with self.assertRaises(ValueError):
                m.describe(val)

    def test_population_separation_and_uniform_mix(self):
        rows = [dict(cohort=code, bucket=str(b), n="720", live=str(x), peer=str(y),
                     live_only=str(x), peer_only=str(y))
                for code in ("NH", "SH") for b, width in enumerate(m.WIDTHS, 1)
                for x, y in [((0, 0) if b<5 else (720, 0) if code=="NH" else (0, 720))]
                for _ in range(width)]
        for code, k in [("NH", 1), ("SH", -1)]:
            result = m.summary(rows, code)
            self.assertEqual(result["design"], str(F(k, 5)))
            self.assertEqual(result["uniform"], str(F(k*48, 394)))
            self.assertEqual(result["fifth_zero"], "0")
            self.assertIsNone(result["within_zero"])
            self.assertEqual(result["within_slope"], "0")
        for key, value in (("bucket", "6"), ("n", "719"), ("live_only", "-1"), ("peer", "1")):
            with self.assertRaises(ValueError):
                m.summary([{**rows[0], key:value}, *rows[1:]], "NH")
        with self.assertRaises(ValueError):
            m.summary(rows[1:], "NH")
        with self.assertRaises(ValueError):
            m.summary(rows, "all")
