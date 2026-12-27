"""Check shared-stream support using independent enumerations and small panels."""
from fractions import Fraction
from itertools import permutations, product
import unittest

from tools.orders_support_bounds import (Bounds, WIDTHS, advance, choices, feasible_choices,
                                         reachable_pairs, tie_possible)
from tools.orders_signs import present, read_signs


def identity(*state):
    return state


def choices_table(origin, mask):
    return {origin: bytes(20)+bytes([mask])}, identity


class Attainable(unittest.TestCase):
    def test_positive_mass_and_literal_zero(self):
        self.assertEqual(list(map(present,["0","1","1-1e-700","2e-700"])),list("0111"))
        line = "SH live-peer sign probabilities + 0 - matched 1 0 0 independent 1-1e-700 0 1e-700"
        entry = "SH live-peer attainable +0- matched 100 independent 101 extrema pp"
        self.assertEqual(read_signs([line],True),read_signs([entry],False))
        for bad in ([line,line],[line.replace("1e-700","-1")]):
            with self.assertRaises(ValueError):
                read_signs(bad,True)
        with self.assertRaises(ValueError):
            read_signs([entry.replace("100","111")],False)

    def test_all_action_subsets(self):
        sets = [tuple(i for i in range(3) if mask >> i & 1) for mask in range(1,8)]
        for a,b in product(sets,repeat=2):
            expected = {(min(a,key=o.index),min(b,key=o.index)) for o in permutations(range(3))}
            self.assertEqual(set(feasible_choices(a,b)), expected)
        self.assertEqual(feasible_choices((None,),(0,1)), ((None,0),(None,1)))

    def test_no_free_choice_at_zero_fuel(self):
        pos = (1,0,0)
        self.assertEqual(choices(pos,({},identity)), (0,))
        for mask in (0,2,3,4,7):
            with self.assertRaises(ValueError):
                choices(pos,choices_table(pos,mask))
        with self.assertRaises(ValueError):
            advance(pos,1,10)
        with self.assertRaises(ValueError):
            advance(1,0,10)
        self.assertEqual(advance(pos,0,0), 1)
        self.assertEqual(advance((1,-3,0),0,0), 0)
        self.assertEqual(advance((40,1,2),2,4), 0)

    def test_equal_and_different_endpoints(self):
        s = (1,0,2)
        any_ = {},identity
        one = choices_table(s,2)
        coast = choices_table(s,1)
        guard = lambda: None
        self.assertEqual(reachable_pairs(s,any_,any_,guard,1), {(0,0),(1,1)})
        self.assertEqual(reachable_pairs(s,any_,one,guard,1), {(0,0),(1,0)})
        self.assertEqual(reachable_pairs(s,coast,one,guard,1), {(1,0)})
        self.assertEqual(reachable_pairs(s,coast,one,guard,2), {(1,0),(1,1)})

    def test_ties_match_integer_enumeration(self):
        widths = (2,3,5)
        samples = [(-2,1),(-1,5),(0,1),(1,7),(-6,0b1000101)]
        for rows in product(samples,repeat=3):
            possible = [[Fraction(start+i,n) for i in range(mask.bit_length()) if mask & (1<<i)]
                        for (start,mask), n in zip(rows,widths)]
            self.assertEqual(tie_possible(rows,widths),any(sum(x)==0 for x in product(*possible)))
        with self.assertRaises(ValueError):
            tie_possible([(0,1)]*2,(2,4))

    def test_zero_in_interval_can_be_impossible(self):
        split = Bounds()
        for i,n in enumerate(WIDTHS):
            for k in range(20*n):
                split.observe(i,(-1,1) if not i and not k else (0,))
        lo,hi,tie = split.limits(1)
        self.assertLess(lo,0)
        self.assertGreater(hi,0)
        self.assertFalse(tie)
        pair = Bounds()
        pair.include(split)
        pair.include(split)
        self.assertEqual(pair.limits(2),(2*lo,2*hi,True))
        with self.assertRaises(ValueError):
            pair.limits(1)
