"""Finite composition bounds, independent of any study file."""
import unittest
from tools.orders_word_witness import at_cap,cheapest,first,literal,score


class WordDistance(unittest.TestCase):
    def compute(self,scores):
        n = len(scores)
        return {p:v for m in range(1,n+1) for p,v in at_cap(scores,m,lambda:None).items()}

    def test_ties_and_tied_first_event(self):
        scores = (-1,0,2,2)
        tab = self.compute(scores)
        self.assertEqual(tab,literal(scores,lambda:None))
        self.assertEqual(first(tab,4,1),(1,2,1))
        self.assertEqual(first(tab,4,0),(2,2,2))
        self.assertEqual(cheapest(scores,1,2),(2,1,1,0))
        self.assertEqual(score(cheapest(scores,1,2),scores),0)

    def test_first_distance_zero_and_unattainable(self):
        self.assertIsNone(first(self.compute((0,0,0)),3,0))
        self.assertEqual(first(self.compute((0,0,0)),3,1),(0,1,0))
        self.assertEqual(first(self.compute((2,-11,5)),3,0),(0,1,0))

    def test_cost_shape_and_bounds(self):
        for values in [(1,4,3,2,1),(-4,-7,1,5,2),(1,0,1,0,1,1)]:
            self.assertEqual(self.compute(values),literal(values,lambda:None))
        for args in (([0,1],1,1),([2,1],2,2),([0,1],0,3),([True,False],1,2)):
            with self.assertRaises(ValueError):
                cheapest(*args)
