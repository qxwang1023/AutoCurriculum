"""Exact simplex witnesses, threshold events, and dual checks."""
from fractions import Fraction as Q
from itertools import product
import unittest

from tools.orders_mixtures import extrema, make_interior, null_ray, path
from tools.orders_mixture_proofs import certify, determinant, solve


class Mixtures(unittest.TestCase):
    def checked(self,rows):
        lo,hi,_ = extrema(rows)
        a = certify(rows,"min",*lo)
        b = certify(rows,"max",*hi)
        return (lo[0],hi[0]),a,b

    def test_both_bounds_can_change_inside(self):
        for rows,answers in ((((1,-2),(-2,1)), (0,1)),
                             (((2,-1),(-1,2)), (1,2)),
                             (((1,-1),(-1,1)), (0,1)),
                             (((1,-1,0),(0,1,-1),(-1,0,1)), (0,2)),
                             (((3,1,-1),(-1,3,1),(1,-1,3)), (2,3)),
                             (((0,0,1),(1,0,0),(0,1,0)), (1,3))):
            self.assertEqual(self.checked(rows)[0],answers)

    def test_zeroes_persistent_or_isolated(self):
        rows = ((1,-2),(-1,2),(0,0),(2,0),(0,1))
        trace,ties = path(rows,1)
        self.assertEqual(ties,[2])
        self.assertEqual([e[0] for e in trace if e[4]], [0,Q(1,3),1])
        self.assertEqual(trace[2][1],[2,3,0])
        self.assertEqual(trace[2][3],(0,1))
        self.assertEqual(trace[-1][3],(3,))
        self.assertEqual(trace[-1][2],1)
        self.assertEqual(path([(1,-3)],1)[0][2][3],(0,1))

    def test_nonuniform_row_weights(self):
        low = self.checked(((1,-2),(-1,4)))
        self.assertEqual(low[0],(1,2))
        self.assertEqual(low[1]["nonuniform"],1)
        equal = self.checked(((-1,2),(1,-4)))
        self.assertEqual(equal[0],(0,1))
        self.assertEqual(equal[2]["nonuniform"],0)  # Row sum (0,-2) is already nonpositive.
        high = self.checked(((-1,2),(2,-5)))
        self.assertEqual(high[0],(0,1))
        self.assertEqual(high[2]["nonuniform"],1)
        with self.assertRaises(ValueError):
            certify(((1,-1),(-1,1)),"min",1,(1,0))
        with self.assertRaises(ValueError):
            certify(((2,-1),(-1,2)),"max",1,(1,0))

    def test_singular_and_algebra(self):
        self.assertIsNone(null_ray([[1,2,-2],[2,4,-4]],3))
        self.assertIsNone(null_ray([[0,1]],2))
        self.assertIsNone(null_ray([[1,1]],2))
        self.assertEqual(null_ray([[-1,2,0],[0,-3,5]],3),(10,5,3))
        self.assertEqual(determinant([(1,2,3),(4,5,6),(7,8,9)]),0)
        self.assertEqual(determinant([(0,1),(1,0)]),-1)
        self.assertEqual(solve([(0,1),(1,0)],(5,7)),(7,5))
        self.assertEqual(make_interior([(1,-3)],(1,0)),(4,1))

    def test_all_two_order_three_split_sign_patterns(self):
        for data in product((-1,0,1),repeat=6):
            rows = tuple(zip(data[:3],data[3:]))
            values,_ = path(rows,1)
            counts = [item[1][0] for item in values]
            self.assertEqual(self.checked(rows)[0],(min(counts),max(counts)))
