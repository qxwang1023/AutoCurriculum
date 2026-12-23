"""Information available to real-time review rules."""
from collections import Counter
from random import Random
import unittest

from autocurriculum.codec import ROOT, read_json
from autocurriculum.feedback.rule_actions import Rule as Actions
from autocurriculum.feedback.rule_support import Rule as Support
from autocurriculum.feedback.rule_backlog import Rule as Backlog
from autocurriculum.feedback.learner import classifier
from autocurriculum.feedback.classroom import Classroom
from tests.test_personalized import settings


class Reviews(unittest.TestCase):
    def test_intermediate_state_counts_change_the_choice(self):
        launches = [(4, -1, 7), (3, -1, 6)]
        for intermediate in (True, False):
            teacher = Support([2]*5,dict(candidates=2, intermediate=intermediate))
            for k in (0,1,0):
                teacher.observe(4,k,launches[k],"120",0,False,0,100)
            # Two launches from row zero, one from row one, plus two actual visits en route.
            chosen, _, detail = teacher.suggest(4,10,100,Random(8))
            self.assertEqual(chosen,0 if intermediate else 1)
            self.assertEqual(detail[1],2 if intermediate else 1)

    def test_log_only_harmonic_support_uses_legal_actions(self):
        rule = Actions([2]*5,dict(candidates=2, intermediate=True))
        for _ in range(10):
            rule.observe(3,0,(4,-2,5),"2",1,False,0,200)
        for c in "012":
            rule.observe(3,1,(5,-2,5),c,0,False,1,200)
        pick, tag, data = rule.suggest(3,100,200,Random(5))
        self.assertEqual((pick,tag),(0,"actions"))
        self.assertEqual(data[1],[0,0,10])
        rule.observe(4,0,(1,0,0),"0",0,True,0,200)
        self.assertEqual(rule.visits[1,0,0],[1])
        self.assertEqual(data[1],[0,0,10])
        rule.observe(3,0,(4,-2,5),"2",0,True,1,200)
        self.assertEqual(data[1],[0,0,10])  # frozen evidence cannot alias a counter

    def test_age_limit_and_censoring(self):
        rule = Backlog([2]*5,dict(memory=20))
        rule.observe(0,0,(1,-1,1),"0",0,False,0,80)
        self.assertEqual(rule.suggest(0,20,80,Random(4))[0],0)
        self.assertIsNone(rule.suggest(0,21,80,Random(4))[0])
        rule.observe(0,0,(1,-1,1),"0",1,False,22,80)
        self.assertIsNone(rule.suggest(0,23,80,Random(4))[0])

    def test_support_key_uses_048(self):
        if not (ROOT/"configs/feedback/048.json").is_file():
            self.skipTest("fuel recipe absent")
        group = classifier(read_json(ROOT/"configs/feedback/048.json")["fuel"])
        for f in range(25):
            self.assertEqual(Support.key(14,-3,f),(14,-3,group(14,-3,f)))

    def test_all_designs_propose_previously_observed_reviews(self):
        cfg = settings()
        sizes = [5,12,30,9,18]
        for path in sorted((ROOT/"configs/feedback").glob("0[67]?.json")):
            rule = read_json(path)["rule"]
            teacher = Classroom(cfg,dict(mode="live",rule=rule),sizes,199)
            seen = [set() for _ in sizes]
            for tick in range(800):
                decision = teacher.draw(tick)
                _, b, ix, reason, _, _ = decision
                if reason not in ("fallback","fresh"):
                    self.assertIn(ix,seen[b],path.name)
                self.assertTrue(0<=ix<sizes[b])
                seen[b].add(ix)
                teacher.observe(b,ix,(1,-2,2),"2",int(tick%2==0),tick%3==0,tick)
