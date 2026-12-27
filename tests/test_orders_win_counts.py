"""Do common resampling indices and intersection counts survive pooling?"""
from collections import Counter
from itertools import combinations_with_replacement, product
import unittest
from tools.orders_win_counts import allocations, binomial, literal, recurrence, size


class Counts(unittest.TestCase):
    def test_alternating_winners(self):
        rows = [(1,0),(0,1)]
        self.assertEqual(allocations(rows)[0], {(0,0):2,(1,0):2})
        rows += [(1,1),(0,0)]
        joint, single, n = recurrence(rows)
        self.assertEqual(n,4)
        self.assertEqual(single,[binomial(n,2)]*2)
        self.assertEqual(joint[4,4],1)
        self.assertEqual(joint[2,0],6)
        self.assertEqual(sum(joint.values()),256)
        self.assertEqual(size(rows), dict(splits=4,masks=4,partial=2,allocations=35,max_layer=5))

    def test_all_two_column_families_with_four_draws(self):
        for rows in combinations_with_replacement(tuple(product((0,1),repeat=2)),4):
            answer = literal(rows)
            self.assertEqual(allocations(rows),answer)
            self.assertEqual(recurrence(rows),answer)

    def test_same_winners_and_duplicates(self):
        for rows in (
            [(1,)*6]*3, [(0,)*6]*2, [(1,0,1,1,0,1)]*3,
            [(1,)*6]*2+[(0,)*6,(1,0,1,1,0,1),(0,1,0,1,0,1)]
        ):
            self.assertEqual(literal(rows),recurrence(rows))
            self.assertEqual(allocations(rows),recurrence(rows))
        res=allocations([(1,1)]*3+[(0,0)])[0]
        self.assertEqual(res,Counter({(i,i):v for i,v in binomial(4,3).items()}))

    def test_shape_check(self):
        for rows in ([], [(0,0),(1,)], [(-1,)], [(0,2)]):
            with self.assertRaises(ValueError):
                size(rows)
