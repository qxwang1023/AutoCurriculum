"""Verify the three-column sign count by literal words and unrelated table sums."""
from collections import Counter
from itertools import product
from random import Random
import unittest

from tools.orders_sign_joint import Projection,b_chunks,blocks,combine,common,formula,literal


def guard():
    pass


class JointCounts(unittest.TestCase):
    def test_half_planes(self):
        rng = Random(1215)
        for i in range(100):
            def pairs(n):
                return {(rng.randrange(-12,13),rng.randrange(-12,13)):rng.randrange(1,99)
                        for _ in range(n)}
            x,y = pairs(5+i%8),pairs(2+i%7)
            c = {rng.randrange(-12,9):rng.randrange(1,9) for j in range(4)}
            expected = [0,0]
            for ((p,q),a),((r,s),b),(t,w) in product(x.items(),y.items(),c.items()):
                value = min(p+r,q+s)+t
                expected[0] += a*b*w*(value<0)
                expected[1] += a*b*w*(value<=0)
            for mode in ("direct","sweep","auto"):
                self.assertEqual(combine(x,y,c,guard,mode)[:2],tuple(expected))

    def test_assignment_at_zero(self):
        for mode in ("direct","sweep","auto"):
            self.assertEqual(combine({(0,0):2},{(0,0):5},{0:3},guard,mode)[:2],(0,30))
            self.assertEqual(combine({(2,1):2},{(1,2):5},{-3:4,-4:7},guard,mode)[:2],(70,110))
            self.assertEqual(combine({}, {(1,0):3}, {0:1}, guard,mode),(0,0,0))

    def test_projection_retains_zero(self):
        # The candidate objects can omit a pruned large total, never a tie.
        p = Projection([-4,4],2,-4)
        p.begin(guard)
        p.add({(1,0):1},1,guard)
        p.check()
        p.begin(guard)
        p.add({(0,-4):1,(1,4):1},1,guard)
        p.check()
        p.begin(guard)
        p.add({(0,-8):1,(1,0):1},1,guard)
        with self.assertRaises(ValueError):
            p.check()
        p.add({(2,0):1},1,guard)
        p.check()

    def test_group_stream_matches_step_recursion(self):
        # Includes a repeated letter, a positive-only group and unequal minima.
        for rows in ([(1,1,-2),(1,1,-2),(2,2,0),(-1,-1,5)],[(4,4,7),(2,2,8)],[(3,3,0)]):
            for k,(reference,_,_) in enumerate(blocks(rows,9,-2,guard)):
                for limit in (1,3,80):
                    counts = Counter()
                    for batch in b_chunks(rows,k,9,-2,guard,limit):
                        self.assertLessEqual(len(batch),limit)
                        counts.update(batch)
                    self.assertEqual(counts,reference)

    def test_word_counts(self):
        samples = [
            ([(0,2,1),(2,0,1)], [(0,0,1)], [0]),
            ([(3,1,-2),(-1,1,2)], [(0,0,1),(0,0,1)], [-1,-1,3]),
            ([(1,-3,4),(0,1,6)], [(2,2,1),(-1,-1,-2)], [-4,11]),
            ([(3,5,12),(4,1,8)], [(4,4,1)], [-3,0,1]),
            ([(1,-1,2)], [(-3,-3,1)], [-1,0,7]),
        ]
        n = 5
        for a,b,c in samples:
            expected = literal(a,b,c,n,guard)
            smallest = min(min(map(min,a+b)),min(c))
            aa,bb = [[m for m,_,_ in blocks(rows,n,smallest,guard)] for rows in (a,b)]
            cc = common(c,n,guard)
            for mode in ("direct","sweep"):
                self.assertEqual(formula((aa,bb,cc),guard,mode),expected)

    def test_collapse_only_after_group_totals(self):
        # Each single letter has minimum zero. Mixing the two letters raises it.
        rows = [(1,0,3),(0,1,3)]
        states = list(blocks(rows,3,-3,guard))
        self.assertEqual(states[2][0],{(0,6):2,(1,6):2})
        self.assertEqual(states[3][0],{(0,9):2})

    def test_work_limits(self):
        with self.assertRaises(ValueError):
            common([-5,0,10000],36,guard)
        with self.assertRaises(ValueError):
            list(blocks([(0,-3,1)],2,-2,guard))
        with self.assertRaises(ValueError):
            literal([(0,1,2)],[(1,1,2)],[0],36,guard)
