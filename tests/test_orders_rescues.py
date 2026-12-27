"""Eligibility reachability is independent of the physical proof."""
from itertools import product
import unittest

from tools.orders_reference import possible,play
from tools.orders_rescues import (PREF,can_differ,can_land,confirm,duration,
                                  first_loss,menu,shortest)


def enumerate_paths(start,read):
    possibilities=[[],[]]
    def advance(h,v,f,tick,history):
        mask=read(h,v,f)
        legal=[i for i in range(min(f,2)+1) if mask==0 or mask&(1<<i)]
        for a in legal:
            w=v+a-1
            y=h+w
            change=history+(((tick,a),) if a!=legal[0] else ())
            if y<=0 or y>40 or tick==24:
                possibilities[int(y<=0 and w>=-1)].append(change)
            else:
                advance(y,w,f-a,tick+1,change)
    advance(*start,1,())
    return [min(lines,key=lambda r:(len(r),r),default=None) for lines in possibilities]


class FailureBoundaries(unittest.TestCase):
    def test_closed_duration_independent_of_fuel(self):
        for s in product(range(1,8),range(-4,3),range(5),range(9)):
            self.assertEqual(can_land(*s),possible(*s),s)
        self.assertTrue(duration(15,-4,5))
        self.assertFalse(duration(15,-4,4))
        self.assertFalse(duration(1,-3,1))

    def test_shortest_over_actual_eligible_paths(self):
        def read(*s):
            return {(1,-1,1):3,(1,0,1):2,(3,-1,3):6}.get(s,0)
        for origin in product(range(1,5),range(-2,2),range(4)):
            brute=enumerate_paths(origin,read)
            for goal,path in enumerate(brute):
                answer=shortest(origin,read,bool(goal))
                self.assertEqual(answer,path)
                if answer is not None:
                    tape=confirm(origin,read,answer,bool(goal))
                    self.assertEqual(len(tape),len(path))

    def test_missing_crossed_with_tied(self):
        def read(*s):
            return 3 if s==(1,-1,1) else 0
        start=(2,-1,2)
        moves=shortest(start,read)
        self.assertEqual(moves,((1,1),(2,1)))
        self.assertEqual([r[2] for r in confirm(start,read,moves,True)],[0,3])
        with self.assertRaises(ValueError):
            confirm(start,read,((1,1),(2,2)),True)
        with self.assertRaises(ValueError):
            confirm(start,read,moves+((3,0),),True)

    def test_eligible_safe_branch_may_still_be_lost(self):
        start=(2,-1,2)
        key=lambda *s:s
        rows={(1,-1,1):bytes([1]*21)}
        read=lambda *s: rows[s][20] if s in rows else 0
        old=play(start,rows,key,20,PREF[0])
        self.assertEqual(old[3],"crash")
        self.assertTrue(can_differ(start,old))
        tick,point,mask,kind,options,safe,allowed=first_loss(start,old)
        self.assertEqual((tick,point,mask,kind),(1,start,0,"missing"))
        self.assertIn(1,safe)
        self.assertIn(1,allowed)
        self.assertIsNone(shortest(start,read))
        strict=play(start,{start:bytes([1]*21)},key,20,PREF[0])
        self.assertEqual(first_loss(start,strict)[-1],())
        self.assertFalse(can_differ(start,strict))
        with self.assertRaises(ValueError):
            menu(0,3)
