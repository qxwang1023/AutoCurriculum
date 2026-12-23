"""Independent assignments, exact ranking, fuel grouping and breadth checks."""
from fractions import Fraction
from random import Random
import unittest

from autocurriculum.codec import ROOT,read_json
from autocurriculum.feedback.learner import classifier
from autocurriculum.feedback.rule_breadth import Rule
from autocurriculum.practice.registration import roster
from autocurriculum.practice.selection import rank,teacher_score


class AssignmentTests(unittest.TestCase):
    def test_seed_range_and_distinct_assignments(self):
        plan=read_json(ROOT/"configs/practice.json")
        r=list(roster(plan))
        self.assertEqual(len(r),56)
        self.assertEqual(sum(s.startswith("R") for s,_,_ in r),36)
        nums=[i for _,seed,students in r for i in [seed,*students]]
        self.assertEqual(len(set(nums)),504)
        self.assertGreaterEqual(min(nums),1000000000)

    def test_rank_exact_fraction_then_id_after_gate(self):
        rows=[dict(fraction=v,adequate=ok,id=k) for k,ok,v in [
            ("107",False,"1"),("101",True,"1/5"),("102",True,"2/10"),("103",True,"20000000000000001/100000000000000000")]]
        self.assertEqual([x["id"] for x in rank(rows)],["103","101","102","107"])

    def test_lower_three_punish_one_lucky_partition(self):
        def pack(numbers):
            return [dict(split=str(i),seed=100+i,auc=0,end=0,
                         exact=dict(auc=Fraction(n,100),end=Fraction(n,100))) for i,n in enumerate(numbers)]
        zero=pack([0]*6)
        a,avg,tail=teacher_score(pack([0,0,0,0,0,6]),zero,zero)
        b,_,_=teacher_score(pack([1]*6),zero,zero)
        self.assertEqual(a,Fraction(3,400))
        self.assertEqual(avg,[.01]*4)
        self.assertEqual(tail,[0.]*4)
        self.assertLess(a,b)


class FuelTests(unittest.TestCase):
    def test_low_fuel_keeps_unique_legal_sets(self):
        for n in range(84,94):
            spec=read_json(ROOT/f"configs/practice/{n:03d}.json")["fuel"]
            group=classifier(spec)
            for h in range(1,22):
                for v in range(-6,3):
                    labels=[group(h,v,f) for f in range(25)]
                    self.assertEqual(labels,sorted(labels))
                    self.assertEqual(labels[:2],[0,1])
                    self.assertGreaterEqual(min(labels[2:]),2)

    def test_energy_boundary_and_speed_symmetry(self):
        group=classifier(dict(kind="energy",height=4,speed=2,offset=2,bias=1))
        self.assertEqual(group(14,-3,6),3)
        self.assertEqual(group(14,-3,7),4)
        self.assertEqual(group(14,3,7),group(14,-3,7))
        with self.assertRaises(ValueError):
            classifier(dict(kind="energy",height=4,speed=2,offset=2,bias=1,low=1))


class BreadthTests(unittest.TestCase):
    def teacher(self,stat="visits"):
        spec=dict(stat=stat,candidates=3,fuel={"kind":"bands","cuts":[1,2,3,6]})
        return Rule([3]*5,spec)

    def test_unseen_is_chosen_without_coordinates(self):
        teacher=self.teacher()
        for i in [0,2]:
            teacher.observe(0,i,(1,0,4),"0",0,True,0,40000)
        index,reason,record=teacher.suggest(0,2,40000,Random(7))
        self.assertEqual((index,reason,record),(1,"unseen",[3,None]))
        self.assertEqual(teacher.start[1],[None]*3)

    def test_actual_intermediate_actions_count(self):
        teacher=self.teacher()
        teacher.observe(0,0,(2,0,4),"01",0,True,0,40000)
        self.assertEqual(teacher.visits[(1,-1,3)],[0,1,0])
        teacher.observe(1,0,(1,-1,3),"1",0,True,2,40000)
        self.assertEqual(teacher.visits[(1,-1,3)],[0,2,0])
        self.assertEqual(len(teacher.visits),2)
