"""Counterexamples for split magnitude versus sign counts."""
from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from tools.orders_margins import balance,mean,omissions


class ConditionalMargins(TestCase):
    def test_opposite_directions(self):
        mirror = balance([3,-1,-1])
        self.assertEqual(mirror,([1,0,2],3,-1,Q(1,3),-1,True))
        self.assertEqual(balance([1,1,-3]),([2,0,1],1,-3,Q(-1,3),1,True))
        self.assertEqual(balance([0,0,-2,1,1,1])[-1],False)
        self.assertFalse(balance([1,1,-9,0])[-1])
        self.assertEqual(balance([0]*36),([0,36,0],None,None,0,0,False))

    def test_ties_and_empty_classes(self):
        self.assertEqual(balance([0,1,0,2])[:5],([2,2,0],Q(3,2),None,Q(3,4),Q(1,2)))
        self.assertEqual(balance([-1,-1,2])[-2:],(-1,False))
        self.assertEqual(omissions([1,-1,1]),(0,1,[],[0,2]))
        self.assertEqual(omissions([-1,3,-1]),(-1,1,[1],[]))
        for row in ([],[1.0,0],[True]):
            with self.assertRaises(ValueError):
                balance(row)
        with self.assertRaises(ValueError):
            omissions([1])

    def test_delete_one_against_literal(self):
        for row in product((Q(-1,7),0,Q(1,3)),repeat=5):
            scores = [mean(row[:j]+row[j+1:]) for j in range(5)]
            self.assertEqual(omissions(row),(min(scores),max(scores),
                             [j for j,v in enumerate(scores) if v*mean(row)<0],
                             [j for j,v in enumerate(scores) if v==0]))
