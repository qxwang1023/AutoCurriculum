"""Counterfactual traces for early propagation, personal feedback and quota gates."""
import unittest

from autocurriculum.codec import ROOT, read_json
from autocurriculum.feedback.learner import classifier
from autocurriculum.feedback.rule_bridge import Rule as Bridge
from autocurriculum.feedback.rule_combined import Rule as Combined
from autocurriculum.feedback.rule_frontier import Rule as Frontier
from autocurriculum.feedback.rule_economy import Rule as Economy
from autocurriculum.feedback.rule_reserve import Rule as Reserve
from autocurriculum.practice.decode import fuel_key
from autocurriculum.practice.statistics import verdict,full_roster


class Menu:
    def __init__(self,*ids):
        self.ids=list(ids)

    def sample(self,items,width):
        assert len(self.ids)==width and set(self.ids)<=set(items)
        return self.ids


def make(cls):
    return cls([4]*5,dict(fuel={"kind":"bands","cuts":[1,2,3,6]},
                           focus="next",candidates=2,until=8000,
                           search=2000,condition="ever",gain=2,factor=2))


def observe(t,i,state,moves,won,*,bits=0,tick=0):
    t.observe(0,i,state,moves,bits,won,tick,40000)


def choose(t,a,b,step):
    return t.suggest(0,step,40000,Menu(a,b))


class EarlyTests(unittest.TestCase):
    def test_candidate_needs_realized_link_and_later_support(self):
        teacher=make(Bridge)
        observe(teacher,0,(2,0,4),"00",False)
        self.assertEqual(choose(teacher,1,0,2),(1,"bridge",[2,-1]))
        observe(teacher,2,(1,-1,4),"1",True,tick=2)
        self.assertEqual(choose(teacher,1,0,3),(0,"bridge",[2,-2]))
        self.assertNotIn((2,0,3),teacher.backed)
        observe(teacher,0,(2,0,4),"01",True,tick=3)
        self.assertIn((2,0,3),teacher.backed)
        self.assertEqual(choose(teacher,1,0,5),(1,"bridge",[2,-1]))
        self.assertEqual(choose(teacher,1,0,8000),(1,"coast",[2,-1]))

    def test_scan_wraps_and_stops_on_schedule(self):
        for cls in (Frontier,Reserve,Combined):
            t=make(cls)
            observe(t,0,(2,0,4),"00",False)
            observe(t,2,(1,-1,4),"1",True,tick=2)
            self.assertEqual(choose(t,3,1,1999),(0,"frontier",[2,-2,3,1]))
            self.assertEqual(choose(t,3,1,2000),(3,"bridge",[2,-1]))
            self.assertEqual(choose(t,3,0,7999)[0],0)
            self.assertEqual(choose(t,3,0,8000)[0],3)


class LateTests(unittest.TestCase):
    def test_success_plus_last_unforced_action(self):
        for cls in (Economy,Combined):
            t=make(cls)
            observe(t,0,(2,0,4),"01",True)
            observe(t,1,(2,0,8),"01",True)
            observe(t,1,(2,0,8),"2000",False,bits=1)
            self.assertEqual(choose(t,0,1,8000),(0,"economy",[2,2]))
            observe(t,1,(2,0,8),"2000",False)
            self.assertEqual(choose(t,0,1,8000),(1,"economy",[2,1]))
            observe(t,1,(2,0,8),"01",True)
            self.assertEqual(choose(t,0,1,8000),(0,"economy",[2,2]))

    def test_revisit_in_same_episode_replaces_latest_action(self):
        t=make(Economy)
        observe(t,0,(2,0,8),"01",True)
        observe(t,0,(2,0,8),"100",False)
        self.assertNotIn((2,0,4),t.prefers_burn)
        self.assertEqual(t.visits[(2,0,4)],[2,1,0])

    def test_minimum_is_local_to_shared_row(self):
        t=make(Reserve)
        observe(t,0,(2,0,10),"01",True)
        observe(t,1,(2,0,8),"01",True)
        observe(t,2,(2,0,3),"01",True)
        self.assertEqual(choose(t,0,1,8000),(1,"reserve",[2,2]))
        self.assertEqual(choose(t,0,2,8000),(2,"reserve",[2,1]))

    def test_independent_classifier_agrees_even_off_the_start_grid(self):
        for n in range(84,94):
            spec=read_json(ROOT/f"configs/practice/{n:03}.json")["fuel"]
            compiled,audit=classifier(spec),fuel_key(spec)
            for h in range(1,41,3):
                for v in range(-13,11):
                    actual=[compiled(h,v,f) for f in range(25)]
                    self.assertEqual(actual,[audit(h,v,f) for f in range(25)])


class RegisteredTests(unittest.TestCase):
    def test_complete_pairing_and_single_clock_control(self):
        plan=read_json(ROOT/"configs/practice.json")
        roster={f"R{i+1:02d}":[8*i+j for j in range(8)] for i in range(36)}
        students=[dict(split=s,seed=k) for s,ks in roster.items() for k in ks]
        rows={name:list(students) for name in plan["arms"]}
        cfg=dict(order=plan["arms"],splits=roster,binding=dict(clock="challenger"))
        full_roster(rows,students,cfg,plan)
        with self.assertRaises(ValueError):
            full_roster({**rows,"clock":students},students,cfg,plan)
        with self.assertRaises(ValueError):
            full_roster(rows,students[:-1],cfg,plan)
        rows["live"][-1]=rows["live"][0]
        with self.assertRaises(ValueError):
            full_roster(rows,students,cfg,plan)

    def test_require_all_four_endpoints_and_both_matches(self):
        tests=read_json(ROOT/"configs/practice.json")["primary"]
        effects={}
        for a,b,k in tests:
            effects.setdefault(a+"-"+b,{})[k]=dict(verdict="gain")
        gates={x:dict(adequate=True) for x in ("clock","yoked")}
        self.assertEqual(verdict(effects,gates)["feedback"],"gain")
        for a,b,k in tests[:4]:
            effects[a+"-"+b][k]["verdict"]="unresolved"
            self.assertEqual(verdict(effects,gates)["feedback"],"unresolved")
            effects[a+"-"+b][k]["verdict"]="gain"
        for key in gates:
            gates[key]["adequate"]=False
            self.assertEqual(verdict(effects,gates)["feedback"],"unmatched")
            gates[key]["adequate"]=True
        effects["baseline-challenger"]["strict"]["verdict"]="loss"
        v=verdict(effects,gates)
        self.assertEqual(v["challenger-baseline"],"unresolved")
        self.assertEqual(v["baseline-legacy"],"gain")
        self.assertEqual(v["feedback"],"gain")


class HistoryTests(unittest.TestCase):
    def test_distinguish_intermediate_exact_and_bin_only_visits(self):
        from autocurriculum.practice.context import trace_support
        train=[[(2,0,9),(1,-1,6)]]
        held=[[(1,-1,9),(1,-1,7),(1,-1,5)]]
        records=[[0,0,"01","soft"],[0,1,"1","soft"]]
        raw=dict(records=records,fuel=dict(kind="bands",cuts=[1,2,3,6]))
        errors=[dict(state=list(s),group=g,kind=k,first=1,action=0) for s,g,k in
                zip(held[0],[4,4,3],["strict","strict","unvisited"])]
        data=dict(errors=errors,curve=[dict(bits=["000"])])
        self.assertEqual(trace_support(train,held,raw,data),[[1,1,2,2]])
        a,b,c=[e["support"] for e in errors]
        self.assertEqual([a["visits"],a["initial"],a["same"],a["lower"]],[2,1,1,1])
        self.assertEqual(b["actions"],[0,2,0])
        self.assertEqual(b["same"],0)
        self.assertEqual(c["visits"],0)

    def test_alignment_needs_both_index_and_bucket(self):
        from autocurriculum.practice.context import compare_teaching
        stats=compare_teaching([[1,3],[1,4],[2,6],[1,4]],[[1,3],[1,5],[1,6]])
        self.assertEqual(stats,dict(common=3,same_bucket=2,same_launch=1))
