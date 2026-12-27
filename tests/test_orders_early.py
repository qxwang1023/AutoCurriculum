"""Hand examples for two diagnostic clocks and paired deletion weights."""
from collections import Counter
from fractions import Fraction as Q
import unittest

from tools.orders_early import (DECISIONS, ENDS, FRAME, Profiles, change_class, play,
                                replay_cut, trace)
from tools.orders_early_omit import L, WEIGHTS, change_bucket, change_dyad


class Early(unittest.TestCase):
    def test_clocks_on_a_late_tie(self):
        start = (2,-1,2)
        rows = {start:bytes([2]*21),(1,-1,1):bytes([3]*21)}
        lookup = lambda *p: rows[p][FRAME] if p in rows else 0
        base,changed = (play(start,rows,lambda *p:p,FRAME,DECISIONS[i]) for i in (0,2))
        self.assertEqual(base[3],"crash")
        self.assertEqual(changed[3],"soft")
        marks = trace(start,base,changed,lookup,2)
        self.assertEqual(marks,[(2,1,31,1,3,0,1,0)])
        self.assertEqual(replay_cut(start,lookup,(1,0,2),1),"crash")
        self.assertEqual(replay_cut(start,lookup,(1,0,2),2),"soft")
        a = Profiles()
        data = Counter()
        a.add(data,2,(99,"fixture",0,1,1,0,start),marks,0,1)
        self.assertEqual(data["tick",2,1],0)
        self.assertEqual(data["tick",2,2],WEIGHTS[1])
        self.assertEqual(data["mark",2,1],WEIGHTS[1])
        self.assertEqual(a.first["fixture",2],0)

    def test_two_changes_required(self):
        start = (2,-1,2)
        lookup = lambda *p:0
        base,changed = (play(start,{},lambda *p:p,FRAME,DECISIONS[i]) for i in (0,2))
        marks = trace(start,base,changed,lookup,2)
        self.assertEqual([ENDS[m[-1]] for m in marks],["crash","soft"])
        self.assertEqual(trace(start,base,base,lookup,0),[])
        with self.assertRaises(ValueError):
            replay_cut((10,-1,1),lambda *p:4,(1,2,0),2)

    def test_elapsed_and_marked_account_for_cancellations(self):
        self.assertEqual([change_class(i) for i in range(6)],
                         ["constant","one","temporary","repeated","temporary","repeated"])
        summary=Profiles()
        changes=Counter()
        ref = (1234,"SH01",0,4,1,1,(1,0,2))
        history = [(2,1,30,2,0,0,1,0),(5,2,30,1,3,0,1,1)]
        summary.add(changes,2,ref,history,0,0)
        self.assertEqual(changes["mark",2,1],-WEIGHTS[4])
        self.assertEqual(changes["mark",2,2],WEIGHTS[4])
        self.assertEqual(changes["tick",2,5],WEIGHTS[4])
        self.assertEqual(sum(changes.values()),0)
        self.assertEqual(summary.counts[2,"temporary"],1)

    def test_renormalize_without_changing_other_groups(self):
        self.assertEqual(change_dyad((20,1,-1),(2,1,-1)),(0,-1,1))
        self.assertEqual(change_bucket((10,-3,1),(1,0,-1),10),
                         (0,Q(-L,30),Q(11*L,90)))
        with self.assertRaises(ValueError):
            change_bucket((0,),(0,),1)
