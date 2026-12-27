"""Literal per-launch verification of persistent row-type conventions."""
import unittest
from random import Random
from tools.orders_separated import (BASE,BRANCH,CELLS,DIAGONAL,EMBEDDED,FULL,expand,
                                    novel,outcomes,outsider,residual,routes,totals,vector)


def literal(origin,read,empty,tie):
    state = origin
    for _ in range(24):
        h,v,f = state
        mask = read(state)
        legal = [x for x in range(3) if x<=f and (not mask or mask>>x&1)]
        a = min(legal,key=lambda x:(tie if mask else empty).index(str(x)))
        v += a-1
        h += v
        if h<=0:
            return int(v>=-1)
        if h>40:
            return 0
        state = h,v,f-a
    return 0


class TwoPriorities(unittest.TestCase):
    def test_legal_membership(self):
        for (k,m),choices in BRANCH.items():
            for j,(e,t) in enumerate(CELLS):
                legal = [x for x in range(k+1) if not m or m&(1<<x)]
                best = min(legal,key=lambda x:(t if m else e).index(str(x)))
                self.assertEqual([a for a,bits in choices if bits>>j&1],[best])
        self.assertEqual(len(set(EMBEDDED)),16)
        self.assertEqual(BASE.bit_count(),16)
        self.assertEqual(expand(65535),BASE)
        self.assertEqual(expand(0),0)
        self.assertEqual(expand(1+(31<<11)),DIAGONAL)

    def test_short_fuel_and_corruption(self):
        # Both empty orders start with 2, but 2 is unaffordable.
        bits = outcomes((1,-1,1),lambda s:0)
        self.assertEqual(vector(bits)[24],0)
        self.assertEqual(vector(bits)[30],1)
        self.assertEqual(outcomes((1,0,0),lambda s:1),FULL)
        self.assertEqual(outcomes((1,0,0),lambda s:0),FULL)
        for bad in (None,False,-1,2,3,8):
            with self.assertRaises(ValueError):
                outcomes((1,0,0),lambda s:bad)
        for bad in (-1,4,True):
            with self.assertRaises(ValueError):
                routes(1,bad)
        with self.assertRaises(ValueError):
            expand(1<<16)

    def test_requery_mask_after_switch(self):
        rng = Random(569)
        for _ in range(98):
            origin = (rng.randrange(1,20),rng.randrange(-4,4),rng.randrange(11))
            rows = {}
            def read(s):
                if s not in rows:
                    rows[s] = rng.randrange(2<<min(2,s[2]))
                return rows[s]
            expected = tuple(literal(origin,read,e,t) for e,t in CELLS)
            self.assertEqual(vector(outcomes(origin,read)),expected)
        self.assertEqual(outcomes((20,0,35),lambda s:2),0)
        self.assertEqual(outcomes((40,3,0),lambda s:1),0)

    def test_new_pair_and_residual(self):
        feature = 1<<16
        self.assertTrue(outsider(feature))
        self.assertTrue(outsider(FULL^feature))
        for known in (0,FULL,DIAGONAL&1):
            self.assertFalse(outsider(known))
        # Both arms change on the diagonal, but never relative to one another.
        self.assertEqual(novel(1|feature,1),((2,feature),))
        self.assertEqual(novel(1,1|feature),((1,feature),))
        self.assertEqual(novel(1,1),())
        row = totals({FULL:30,feature:2,0:7})
        self.assertEqual(sum(row),36*30+2)
        self.assertEqual(residual(row,16),2)
        self.assertEqual(residual(row,0),0)
        self.assertEqual([residual(row,j) for j in range(36)], [2*int(j==16) for j in range(36)])


if __name__=="__main__":
    unittest.main()
