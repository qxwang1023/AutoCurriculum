from random import Random
from copy import deepcopy
import unittest

from autocurriculum.multi.policy_balance import Policy
from autocurriculum.multi.development import merit, pair
from autocurriculum.multi.selection import rank

SIZES=(322,267,214,161,108)


class Feedback(unittest.TestCase):
    def test_every_control_keeps_static_settings(self):
        from autocurriculum.codec import ROOT,read_json
        for path in (ROOT/"configs/design").glob("???.json"):
            raw=read_json(path)
            self.assertTrue(raw["recipe"]["feedback"])
            self.assertEqual(raw["control"],{**raw["recipe"],"feedback":False})
            self.assertTrue(raw["hypothesis"] and raw["change"] and raw["parent"])

    def test_geometric_history_forgets_older_outcomes(self):
        from autocurriculum.multi.policy_ema import Policy as Exponential
        ema=Exponential(SIZES,dict(feedback=True,scale=8,window=3))
        self.assertEqual(ema.plan(0,40000).probabilities,(.2,)*5)
        for b in [1,2]:
            for i in range(2):
                ema.record_lesson(b,i,(1,0,0),"0",b==i+1)
        decision=ema.plan(10,40000)
        self.assertGreater(decision.probabilities[1],decision.probabilities[2])
        self.assertAlmostEqual(decision.evidence[1][0],2/3)
        self.assertAlmostEqual(decision.evidence[2][0],4/3)

    def test_clock_changes_only_at_budget_boundaries(self):
        from autocurriculum.multi.policy_clock import Policy as Clock
        for flag in (True,False):
            clock=Clock(SIZES,dict(feedback=flag,schedule=[[.2,[1,1,1,1,2],8],[1,[1]*5,8]]))
            early=clock.plan(7999,40000)
            self.assertGreater(early.probabilities[4],.2)
            self.assertEqual(clock.plan(8000,40000).probabilities,(.2,)*5)
            for i in range(100):
                clock.record_lesson(4,i,(1,0,0),"0",False)
            p=clock.plan(14000,40000)
            self.assertEqual(p.probabilities[4]>.2,flag)
            self.assertGreaterEqual(min(p.probabilities),.05)
            self.assertAlmostEqual(sum(p.probabilities),1)

    def test_spaced_review_only_after_enough_history(self):
        from autocurriculum.multi.policy_review import Policy as Review
        for flag in (True,False):
            teacher=Review(SIZES,dict(feedback=flag,retry=1,start=.25,streak=2,delay=3))
            for i in [5,5,9,12,11]:
                teacher.record_lesson(4,i,(1,0,0),"0",False)
            self.assertIsNone(teacher.revisit(4,Random(1)))
            teacher.plan(10000,40000)
            self.assertEqual(teacher.revisit(4,Random(1)),5)
            teacher.record_lesson(4,5,(1,0,0),"0",True)
            self.assertIsNone(teacher.revisit(4,Random(1)))
            for i in [19,22,32]:
                teacher.record_lesson(4,i,(1,0,0),"0",True)
            self.assertEqual(teacher.revisit(4,Random(1)),None if flag else 5)

    def test_independent_cycles_and_matched_coverage(self):
        from autocurriculum.multi.policy_coverage import Policy as Cycle
        one, two = (Cycle(SIZES, dict(feedback=flag)) for flag in (True,False))
        a, b = Random(13), Random(13)
        for cycle in range(2):
            paths = []
            for i in range(SIZES[2]):
                one.revisit(i%2, a)
                paths.append(one.revisit(2, a))
            self.assertEqual(paths, [two.revisit(2, b) for _ in range(SIZES[2])])
            self.assertEqual(sorted(paths), list(range(SIZES[2])))

    def test_error_tilt_and_control(self):
        active=Policy(SIZES,dict(feedback=True,window=3))
        static=Policy(SIZES,dict(feedback=False,window=3))
        for teacher in (active,static):
            self.assertEqual(teacher.plan(0,40000).probabilities,(.2,)*5)
            for b in range(5):
                for i in range(20):
                    teacher.record_lesson(b,i,(1,0,0),"0",b!=4)
        p=active.plan(100,40000)
        self.assertGreater(p.probabilities[4],p.probabilities[0])
        self.assertEqual(p.evidence[-1],(0,3))
        self.assertEqual(p.evidence[0],(3,3))
        self.assertEqual(static.plan(100,40000).probabilities,(.2,)*5)
        self.assertGreaterEqual(min(p.probabilities),.05)
        self.assertAlmostEqual(sum(p.probabilities),1)
        self.assertIsNone(active.revisit(1,Random(1)))

    def test_merit_and_numeric_tie_rule(self):
        effect={"auc":{"mean":.01},"end":{"mean":.004}}
        self.assertAlmostEqual(merit(effect,.25),.0075)
        items=[dict(id=k,score=s) for k,s in [("022",2),("021",2),("017",1),("018",3)]]
        self.assertEqual([v["id"] for v in rank(items,3)],["018","021","022"])
        with self.assertRaises(ValueError):
            rank([items[0],items[0]])

    def test_pair_by_split_and_seed_then_mean(self):
        def row(s,k,n):
            return dict(split=s,seed=k,auc=n,end=n,b5=n,worst=n,forget=n,restricted_steps=n)
        a=[row("D1",1,.8),row("D1",2,.4),row("D2",3,.2)]
        b=[row("D2",3,.1),row("D1",2,.4),row("D1",1,.4)]
        result=pair(a,b)
        self.assertAlmostEqual(result["auc"]["mean"],.15)
        missing=deepcopy(b)
        missing[0]["split"]="D3"
        with self.assertRaises(ValueError):
            pair(a,missing)
