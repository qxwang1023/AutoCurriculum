"""Synthetic counterfactuals with a shared, persistent missing-row convention."""
import unittest
from collections import Counter
from fractions import Fraction as Q
from itertools import product

from autocurriculum.precision.policies import Frozen
from tools.orders_add_ties import departure, moves, replay


class AddTies(unittest.TestCase):
    def test_restores_the_new_default_after_the_first_tie(self):
        pos = 1,0,3
        model = Frozen(lambda h,v,f:f,{pos:3})
        scores,changes = replay(model,[[pos]],"210",lambda:None)
        self.assertEqual(scores,(["1"],["0"],["0"]))
        _,event = changes[1,0]
        self.assertEqual(event[:4],((1,0,0),1,pos,3))
        self.assertEqual(event[4],("0","12000","12000"))
        self.assertEqual(event[5],(None,2,2))

    def test_second_tie_can_be_essential(self):
        pos = 1,0,3
        model = Frozen(lambda h,v,f:f,{pos:3,(1,0,2):5})
        scores,changes = replay(model,[[pos]],"210",lambda:None)
        self.assertEqual(scores,(["1"],["1"],["0"]))
        _,event = changes[1,0]
        self.assertEqual(event[4],("0","10","12000"))
        self.assertEqual(event[5],(None,None,2))

    def test_same_tape_and_impossible_change(self):
        pos = 1,0,3
        model = Frozen(lambda h,v,f:f,{})
        flags,changes = replay(model,[[pos]],"210",lambda:None)
        self.assertEqual(len({x[0] for x in flags}),1)
        self.assertFalse(changes)
        with self.assertRaises(ValueError):
            departure(model,pos,"210","0","12000")

    def test_sign_transitions_keep_ties_and_zero_crossings(self):
        grid = list(product((-Q(1,53),0,Q(1,35)),repeat=3))
        tally = moves(grid)
        self.assertEqual(tally,Counter("".join(x) for x in product("-0+",repeat=3)))
        self.assertEqual(moves([(1,0,-1),(0,0,1),(1,1,1)]),{"+0-":1,"00+":1,"+++":1})
