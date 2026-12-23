"""Guard the independent Z panel, greedy policies, ordered pairings and exact votes."""
from base64 import b64encode
from copy import deepcopy
from fractions import Fraction
import math
import unittest
import zlib

from autocurriculum.codec import ROOT,read_json
from autocurriculum.feedback.inference import interval
from autocurriculum.feedback.learner import Learner
from autocurriculum.feedback.measure import evaluate as full_evaluation
from autocurriculum.precision.batch import check_rows
from autocurriculum.precision.policies import (Frozen,STEPS,pack,unpack,verify,winners,evaluate)
from autocurriculum.precision.registration import registered,roster,pools
from autocurriculum.precision.run import groups,label
from autocurriculum.precision.statistics import analyze,block_comparisons,gated

FUEL=dict(bias=1,height=4,kind="energy",low=4,minimum=4,offset=2,speed=2)


def frames():
    series=[]
    for j,s in enumerate(STEPS):
        q=[]
        if j:
            q.extend([[1,0,0,0.,100.,200.],[1,-1,1,0.,0.,55.],
                      [2,0,3,1.,1.,1.],[15,-4,5,.1,.2,.3]])
        if j>=10:
            q[2][-3:]=[-1.,2.,2.]
            q.append([40,2,4,.12,-.5,.2])
        if j==20:
            q[2][-3:]=[.8,.1,.3]
        series.append(dict(step=s,q=q))
    return series


class PolicyTests(unittest.TestCase):
    def test_later_allocation_changes_and_ties(self):
        series=frames()
        policy=pack(series)
        verify(series,policy)
        view=unpack(policy)
        self.assertEqual(view[0],{})
        self.assertNotIn((40,2,4),view[9])
        self.assertEqual(view[10][40,2,4],4)
        self.assertEqual(view[1][1,0,0],1)
        self.assertEqual(view[1][1,-1,1],3)
        self.assertEqual([view[t][2,0,3] for t in (1,9,10,19,20)],[7,7,6,6,1])
        for snapshot,data in zip(series,view):
            teacher=Learner(dict(alpha=.1,gamma=.9),FUEL,snapshot["q"])
            model=Frozen(lambda h,v,f:teacher.key((h,v,f))[2],data)
            for state in [(2,0,3),(15,-4,8),(40,2,4),(1,-1,1),(1,0,0),(12,0,6)]:
                self.assertEqual(model.greedy(state),teacher.greedy(state))

    def test_bad_inputs_fail_closed(self):
        for index in (0,2,20):
            series=frames()
            series[index]["q"].append([0,0,4,.5,.2,.4])
            with self.assertRaises(ValueError):
                pack(series)
        for block in ([255],[1,0],[255,255,10,8,0],[255,255,10,1,0],[255,255,10,9],
                      [255,255,10,10,0],[255,255,10,9,9,0]):
            with self.assertRaises(ValueError):
                unpack(b64encode(zlib.compress(bytes(block))))
        with self.assertRaises(ValueError):
            winners(2,[math.nan,0.,1.])
        missing=frames()
        missing[5]["q"]=[]
        with self.assertRaises(ValueError):
            pack(missing)
        changed=frames()
        changed[-1]["q"][-1][-3:]=[.9,.8,.3]
        with self.assertRaises(ValueError):
            verify(changed,pack(frames()))

    def test_offline_paths_from_greedy_snapshots(self):
        cfg=dict(student=dict(alpha=.1,gamma=.9),steps=40000,stride=2000)
        raw=dict(snapshots=frames(),fuel=FUEL)
        held=[[(1,0,0)],[(1,-1,1)],[(15,-4,8)],[(2,0,3)],[(12,1,5)]]
        shift=[[(17,0,15)]]
        full=full_evaluation(cfg,raw,held,lambda:None,shift=shift)
        slim=evaluate(dict(policy=pack(frames())),held,shift,FUEL,lambda:None)
        self.assertEqual(slim["shift"],full["shift"])
        self.assertEqual([v["bits"] for v in slim["curve"]],[v["bits"] for v in full["curve"]])
        for x,y in zip(full["errors"],slim["errors"],strict=True):
            for k in ("b","i","first","kind","action","possible"):
                self.assertEqual(x[k],y[k])
            self.assertEqual(y["path"],full["curve"][-1]["paths"][x["b"]][x["i"]])


class DesignTests(unittest.TestCase):
    def test_same_eligibility_independent_draws(self):
        plan,cfg,data=registered(ROOT)
        old=read_json(ROOT/"runs/121/config.json")
        self.assertEqual(cfg["arms"]["clock"],old["arms"]["challenger"])
        self.assertEqual(cfg["arms"]["live"],old["arms"]["live"])
        all_ids=[v for s,seed,ids in roster(plan) for v in (seed,*ids)]
        self.assertEqual(len(set(all_ids)),1188)
        self.assertEqual(len(set(label(g) for g in groups(cfg))),576)
        with self.assertRaises(ValueError):
            pools(ROOT,data,"Z01","dev")
        with self.assertRaises(ValueError):
            analyze(cfg,plan,{m:[] for m in cfg["order"]},[],lambda:None)

    def test_all_blocks_including_ties(self):
        roster={"Z01":list(range(32)),"Z02":list(range(32,64))}
        pairs={(s,k):Fraction(0 if s=="Z02" else (-1 if k<8 else 1),17)
               for s,ids in roster.items() for k in ids}
        rows=block_comparisons(pairs,roster,[8,16,32])
        self.assertEqual([r["ties"] for r in rows],[1,1,1,1,2,1,1])
        self.assertEqual([r["positive"] for r in rows],[0,1,1,1,0,1,1])
        self.assertEqual(rows[-1]["mean"],float(Fraction(1,68)))

    def test_positive_average_requires_votes_and_both_gates(self):
        for wins in (26,27):
            values={k:Fraction(int(k<wins),5) for k in range(36)}
            test=interval(values,[list(range(36))]*3,
                          dict(resamples=3,intervals=[[0,2],[0,2]],positive_splits=27),True)
            self.assertGreater(test["adjusted_low"],0)
            self.assertEqual(test["verdict"],"gain" if wins==27 else "unresolved")
        checks={k:{"adequate":True} for k in ("yoked","clock")}
        tests={"live-"+k:{q:dict(verdict="gain") for q in ("auc","end")} for k in checks}
        self.assertEqual(gated(tests,checks)["feedback"],"gain")
        tests["live-clock"]["end"]["verdict"]="unresolved"
        self.assertEqual(gated(tests,checks)["feedback"],"unresolved")
        checks["yoked"]["adequate"]=False
        self.assertEqual(gated(tests,checks)["feedback"],"unmatched")

    def test_exact_order_and_donor(self):
        cfg={"order":["clock","live","yoked"]}
        sample=dict(episodes=2000,wins=[20]*5,cut=0,explored=4,distinct=55,policy="fake",
                    draws=[[20]*5]*20,paid=[[400]*5]*20,reasons={})
        sample.update({k:"0"*64 for k in ("audit","decisions","learning","q","tape")})
        items=[]
        for m in cfg["order"]:
            for seed in (1,2):
                obj=dict(sample,method=m,seed=seed)
                if m=="live":
                    obj["reasons"]={"late_counts":2000}
                elif m=="yoked":
                    obj["peer"]=dict(donor=3-seed,source=sample["tape"],draws=2000,donor_draws=2000,
                                     task_tv=0,overlap=1,padded=0,unused=0,tail_steps=0,common_steps=40000)
                items.append(obj)
        check_rows(cfg,("Z01",1,2),items)
        for field,val in (("donor",2),("overlap",.99),("source","a"*64),("draws",1000)):
            bad=deepcopy(items)
            bad[-1]["peer"][field]=val
            with self.assertRaises(ValueError):
                check_rows(cfg,("Z01",1,2),bad)
        with self.assertRaises(ValueError):
            check_rows(cfg,("Z01",1,2),items[::-1])
