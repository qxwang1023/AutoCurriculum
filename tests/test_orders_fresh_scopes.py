"""The first-departure identity and three permitted fresh-choice scopes."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
import unittest

from tools.orders_fresh_scopes import SCOPES, audit, effects, scope_census, prefix


class FreshScope(unittest.TestCase):
    def test_requires_both(self):
        def read(h,v,f):
            return 3 if (h,v,f)==(1,-1,1) else 0
        tests={k:audit((2,-1,2),read,k) for k in SCOPES}
        self.assertEqual([x["fresh"] for x in tests.values()],[0,0,Q(1,6)])
        joint=tests["both"]
        self.assertEqual(joint["base"],0)
        self.assertEqual(joint["empty"],Q(1,6))
        self.assertEqual(joint["mass_empty"],Q(2,3))
        self.assertEqual(joint["once"],0)
        self.assertEqual(joint["later_gain"],Q(1,6))
        self.assertEqual(joint["later_loss"],0)

    def test_stable_prefix_and_affordability(self):
        for scope in SCOPES:
            success=audit((1,0,0),lambda *s:0,scope)
            self.assertEqual((success["same"],success["fresh"]),(1,1))
            fail=audit((2,-1,2),lambda *s:1,scope)
            self.assertEqual((fail["same"],fail["fresh"]),(1,0))
        for bad in (-1,2,4,True):
            with self.assertRaises(ValueError):
                audit((1,0,0),lambda *s:bad,"empty")
        with self.assertRaises(ValueError):
            audit((1,0,0),lambda *s:0,"either")
        with self.assertRaises(ValueError):
            prefix(0,{0:bytes(21)},20)
        self.assertEqual(prefix(0,{},20),0)

    def test_enumerated_probabilities(self):
        s=(3,-1,3)
        for m,q in product(range(8),repeat=2):
            decisions={s:m,(2,-1,2):q}
            read=lambda *key: decisions.get(key,0)
            for scope in SCOPES:
                def probability(h,v,f,t):
                    if h<=0:
                        return Q(v>=-1)
                    if t==0 or h>40:
                        return Q()
                    mask=read(h,v,f)
                    actions=[a for a in range(3) if a<=f and (not mask or mask & (1<<a))]
                    if (mask and scope=="empty") or (not mask and scope=="tie"):
                        actions=actions[:1]
                    return sum(probability(h+v+a-1,v+a-1,f-a,t-1) for a in actions)/len(actions)
                result=audit(s,read,scope)
                self.assertEqual(probability(*s,24),result["fresh"])
                if scope!="both":
                    other="empty" if scope=="tie" else "tie"
                    self.assertEqual(result["mass_"+other],0)

    def test_hidden_cancellation_is_counted(self):
        rows={k:Counter(base=1,fresh=Q(1,2),whole=Q(1,2)) for k in SCOPES}
        rows["tie"]["fresh"]=Q(1,3)
        observed=Counter()
        scope_census(observed,rows)
        self.assertEqual(observed["hidden_single"],1)
        self.assertEqual(observed["difference_interaction_pos"],1)
        self.assertEqual(effects(dict(base=1,empty=1,tie=0,both=1)),(0,-1,0,1))
