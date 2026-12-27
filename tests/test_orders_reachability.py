"""Physics witnesses from direct action strings, independent of the replayed students."""
from itertools import product
import unittest

from tools.orders_reachability import backward, branches, reachable, successors


class TinyClock:
    def check(self):
        pass

    def batch(self):
        from contextlib import nullcontext
        return nullcontext()


def successful(origin, actions):
    h,v,f = origin
    for j,a in enumerate(actions,1):
        if f < a:
            return False
        f -= a
        v += a-1
        h += v
        if not (1 <= h <= 40):
            return h == 0 and v == -1 and j == len(actions)
    return False


class LandingProof(unittest.TestCase):
    def test_direct_enumeration_at_both_puzzles(self):
        for height,actions in ((14,(1,1,2,2,2)),(15,(0,2,2,2,2))):
            start = (height,-4,8)
            # t <= f + initial velocity + 1 = 5 on both starts.
            safe = [s for t in range(1,6) for s in product(range(3),repeat=t) if successful(start,s)]
            self.assertIn(actions,safe)
            self.assertEqual({s[0] for s in safe}, {actions[0]})
            for seq in safe:
                self.assertEqual(sum(seq),len(seq)+3)

    def test_layers_count_strings_once(self):
        starts = {(h,v,f) for h in range(1,5) for v in (-2,-1,0) for f in range(4)}
        clock = TinyClock()
        layers,_ = reachable(clock,starts)
        solved,_,_ = backward(clock,layers)
        for start in starts:
            feasible = [s for t in range(1,start[2]+start[1]+2) for s in product(range(3),repeat=t)
                        if successful(start,s)]
            counts = [sum(s[0] == a for s in feasible) for a in range(min(2,start[2])+1)]
            self.assertEqual(counts,[x for a,x,flags in branches(start,24,solved[23])])
            ways,times,winning = solved[24][start]
            self.assertEqual(ways, len(feasible))
            self.assertEqual({len(s) for s in feasible},{j for j in range(25) if times>>j & 1})
            self.assertEqual({s[0] for s in feasible},{a for a in range(3) if winning>>a & 1})

    def test_last_step_and_clipping(self):
        self.assertEqual(list(successors((1,0,0),1)),[(0,(0,-1,0),"soft")])
        self.assertEqual(list(successors((1,-4,0),1)),[(0,(0,-5,0),"crash")])
        self.assertEqual(list(successors((2,0,0),1)),[(0,(1,-1,0),"timeout")])
        self.assertEqual(list(successors((40,2,0),1)),[(0,(41,1,0),"escape")])
