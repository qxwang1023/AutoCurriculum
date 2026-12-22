import unittest
from autocurriculum.codec import ROOT,read_json
from autocurriculum.multi.inference import complete_roster,effect,resamples


class SplitInference(unittest.TestCase):
    def test_influence_and_rescued_orientation(self):
        from collections import Counter
        from autocurriculum.multi.diagnostics import leave_one_out, changes
        result=leave_one_out({"a":.03,"b":.04,"c":-.01})
        self.assertEqual(result["omit_for_low"],"b")
        self.assertAlmostEqual(result["high"],.035)
        self.assertAlmostEqual(result["low"],.01)
        freq=changes(Counter({"11":15,"10":3,"01":1,"00":1}))
        self.assertAlmostEqual(freq["rate"],.1)
        self.assertEqual(freq["rescued"],3)
        self.assertEqual(freq["lost"],1)

    def test_exact_ties_after_averaging_two_different_proportions(self):
        from autocurriculum.multi.tables import exact_scores
        from autocurriculum.multi.inference import delta
        def row(n):
            bits=["1","1","1","1","1"*n+"0"*(35-n)]
            curve=[dict(step=t,bits=bits) for t in [0,2000,4000]]
            scores=exact_scores(dict(curve=curve,shift=curve[-1]))
            return dict(exact=scores,end=float(scores["end"]),auc=float(scores["auc"]))
        a={("S01",1):row(21),("S01",2):row(35)}
        b={("S01",1):row(27),("S01",2):row(29)}
        self.assertEqual(delta(a,b,"end","S01",[1,2]),0.)
        self.assertEqual(delta(a,b,"auc","S01",[1,2]),0.)
        self.assertEqual(delta(a,b,"auc","S01",[1,2],4),0.)

    @classmethod
    def setUpClass(cls):
        cls.plan=read_json(ROOT/"configs/multisplit.json")["confirmation"]
        cls.draws=resamples(16,cls.plan)

    def test_adjustment_and_sign_requirements(self):
        def result(values,primary=True):
            return effect({str(i):value for i,value in enumerate(values)},self.plan,self.draws,primary)
        positive=result([.5]*12+[-.001]*4)
        self.assertEqual(positive["verdict"],"gain")
        self.assertEqual(positive["positive"],12)
        self.assertLessEqual(positive["adjusted_low"], positive["low"])
        insufficient=result([.5]*11+[-.001]*5)
        self.assertGreater(insufficient["adjusted_low"],0)
        self.assertEqual(insufficient["verdict"],"unresolved")
        self.assertEqual(result([-.5]*16)["verdict"],"loss")
        self.assertEqual(result([0]*16)["verdict"],"unresolved")
        self.assertNotIn("verdict",result([.5]*16,False))

    def test_whole_partition_resampling(self):
        values=dict.fromkeys([f"S{i}" for i in range(16)],0.)
        values["S0"]=.16
        r=effect(values,self.plan,self.draws,True)
        self.assertEqual(r["n"],16)
        self.assertEqual(r["mean"],.01)
        self.assertEqual(r["low"],0.)
        self.assertEqual(r["ties"],15)
        self.assertEqual(r["verdict"],"unresolved")

    def test_reject_partial_or_duplicate_seed_lists(self):
        cfg=dict(splits={"S1":[1,2],"S2":[3,4]},steps=40000,stride=2000,order=["uniform"])
        entries=[dict(seed=k,split=s,steps=list(range(0,40001,2000))) for s,ss in cfg["splits"].items() for k in ss]
        complete_roster({"uniform":entries},cfg)
        with self.assertRaises(ValueError):
            complete_roster({"uniform":entries[:-1]},cfg)
        with self.assertRaises(ValueError):
            complete_roster({"uniform":entries[:-1]+entries[:1]},cfg)
        entries[0]["steps"].pop(1)
        with self.assertRaisesRegex(ValueError,"clock"):
            complete_roster({"uniform":entries},cfg)
