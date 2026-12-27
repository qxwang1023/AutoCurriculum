"""Exact path identities, including second choices of a different type."""
from fractions import Fraction
import unittest

from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.randomness import DEN, UNIT, difference
from tools.orders_random_verify import branch


class RandomMechanisms(unittest.TestCase):
    def check(self, records, origin):
        policy = Policy(lambda h,v,f:min(f,2), records)
        v, results, first, counts, credits = difference(policy, origin, lambda: None)
        stamp, seq, n, fresh, common, second = branch(origin, lambda *s:policy.mask(s), lambda: None)
        self.assertEqual((results, counts), (seq,n))
        self.assertEqual(stamp, (first[0],first[-1],first[2]))
        self.assertEqual(Fraction(v, DEN), fresh)
        self.assertEqual(sum(credits.values()), (fresh-common)*UNIT)
        for key in ("EE","ET","TE","TT"):
            self.assertEqual(Fraction(credits[key], UNIT),second[key])
        return fresh, common, credits

    def test_one_flexible_step_is_neutral(self):
        # From height one with unit reserve the first step lands or crashes immediately.
        self.assertEqual(self.check({}, (1,-1,1))[:2], (Fraction(1,2), Fraction(1,2)))
        self.assertEqual(self.check({(1,-1,1):3}, (1,-1,1))[:2], (Fraction(1,2), Fraction(1,2)))

    def test_full_empty_hand_check(self):
        fresh, common, terms = self.check({}, (2,0,2))
        self.assertEqual(fresh, Fraction(11,36))
        self.assertEqual(common, 0)
        self.assertEqual(terms["EE"], 11*UNIT//36)

    def test_exact_same_law_different_evidence(self):
        # An all-way tie offers the same choices as a missing row.
        for a in (0,7):
            for b in (0,3):
                masks = {k:v for k,v in [((2,-1,2),a),((1,-1,1),b)] if v}
                fresh, common, terms = self.check(masks,(2,-1,2))
                label = ("T" if a else "E")+("T" if b else "E")
                self.assertNotEqual(fresh, common)
                self.assertEqual(sum(terms.values()),terms[label])

    def test_no_basis_for_an_index_row(self):
        p = Policy(lambda h,v,f:min(f,2), {})
        self.assertIsNone(branch((1,0,0),lambda *s:p.mask(s),lambda:None))
        with self.assertRaises(ValueError):
            difference(p,(1,0,0),lambda:None)
