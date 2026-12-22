from random import Random
from copy import deepcopy
import unittest

from autocurriculum.multi.policy_balance import Policy
from autocurriculum.multi.development import merit, pair
from autocurriculum.multi.selection import rank

SIZES=(322,267,214,161,108)


class Feedback(unittest.TestCase):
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
