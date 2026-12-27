"""Hand and brute force checks for the synchronized-tick supplement."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
import unittest

from tools.orders_coupling import flow
from tools.orders_decisions import Diagram, TOTAL, SizeLimit, flight
from tools.orders_sync import integrated, cases_with_one_switch, switches, trace


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.d = Diagram(lambda:None)
        self.z = self.d.constant(0)
        self.a = self.d.constant(1)

    def test_equal_branches_and_lost_ticks(self):
        zero,one = self.z,self.a
        d = self.d
        x = d.branch(19,[zero,zero,one,one,zero,zero])
        self.assertEqual(d.branch(2,[x]*6),x)
        self.assertEqual(d.support(x),{19})
        self.assertEqual(d.fixed(x),(0,0,1,1,0,0))
        self.assertEqual(d.law(x),{0:2*TOTAL//3,1:TOTAL//3})
        self.assertEqual(d.weighted([(x,1),(x,-1)]),zero)
        self.assertEqual(integrated(d.law(x)),Q(1,3))
        self.assertEqual(d.first(x,bool),(2,)*24)
        self.assertEqual(d.first(x,bool,switches=False),(0,)*18+(2,)+(0,)*5)
        self.assertIsNone(d.first(zero,bool))

    def test_incompatible_minima_are_not_added(self):
        d = self.d
        left = d.branch(1,[self.z]*3+[self.a]*3)
        right = d.transform(left,lambda x:1-x)
        self.assertEqual(d.weighted(((left,1),(right,1))),self.a)
        self.assertEqual(d.law(d.weighted([(left,2),(right,-2)])),{-2:TOTAL//2,2:TOTAL//2})

    def test_switch_optimization_and_ordering(self):
        d = self.d
        # The minimum cost permits a switch at ticks 3 through 6.
        y = d.branch(6,[self.z]*4+[self.a]*2)
        p = d.branch(2,[y]+[self.z]*5)
        self.assertEqual(switches(d.first(p,bool)),[(1,"012"),(6,"201")])
        y = d.branch(6,[self.a]+[self.z]*5)
        p = d.branch(2,[self.z]*4+[y]*2)
        self.assertEqual(switches(d.first(p,bool)),[(1,"201"),(3,"012")])
        self.assertEqual(d.law(p)[1],TOTAL//18)

    def test_agrees_with_explicit_priority_words(self):
        d = self.d
        y = d.branch(4,[self.z,self.a]*3)
        p = d.branch(1,[y,self.z,self.z,y,self.a,self.a])
        q = d.branch(3,[y,y,self.z,self.a,self.z,self.z])
        combined = d.weighted([(p,-5),(q,3),(p,1)],2)
        counts = Counter()
        choices = []
        for codes in product(range(6),repeat=4):
            seq = codes+(codes[-1],)*20
            v = 2-4*d.evaluate(p,seq)+3*d.evaluate(q,seq)
            counts[v]+=6**20
            if v<0:
                choices.append((len(switches(seq)),seq))
        self.assertEqual(d.law(combined),counts)
        self.assertEqual(d.first(combined,lambda v:v<0),min(choices)[1])
        self.assertEqual(len(set(cases_with_one_switch())),696)

    def test_physics_reaches_new_states(self):
        d = self.d
        start = (2,-1,2)
        empty = lambda p:0
        late = lambda p:2 if p==start else 0
        a,b = flight(d,empty,start),flight(d,late,start)
        self.assertEqual(integrated(d.law(a)),Q(1,6))
        self.assertEqual(integrated(d.law(b)),Q(1,2))
        p,q,c = flow(start,empty,late)
        joint = d.law(d.weighted([(a,2),(b,1)]))
        self.assertEqual([Q(joint[i],TOTAL) for i in range(4)],[1-p-q+c,q-c,p-c,c])
        for x in range(6):
            for y in range(6):
                s = (x,)+(y,)*23
                self.assertEqual(d.evaluate(a,s),trace(start,empty,s)[1]=="soft")
                self.assertEqual(d.evaluate(b,s),trace(start,late,s)[1]=="soft")

    def test_domain_limits(self):
        d = self.d
        with self.assertRaises(ValueError):
            d.branch(1,[d.branch(1,[self.z]*4+[self.a]*2)]*6)
        with self.assertRaises(ValueError):
            flight(d,lambda _:2,(1,0,0))
        with self.assertRaises(SizeLimit):
            Diagram(lambda:None,0).constant(0)
