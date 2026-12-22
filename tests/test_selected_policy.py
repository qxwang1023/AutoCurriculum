"""Check the published 031 formula separately from the selection machinery."""
from math import exp
from random import Random
import unittest

from autocurriculum.codec import ROOT, read_json
from autocurriculum.multi.engine import teacher_for


class SelectedPolicy(unittest.TestCase):
    def setUp(self):
        self.trial = read_json(ROOT/"configs/design/031.json")
        self.sizes = (322,267,214,161,108)
        self.tutor = teacher_for("adaptive",self.trial["recipe"],self.sizes,{})
        self.fixed = teacher_for("static",self.trial["control"],self.sizes,{})

    def test_clock_prior_and_control_independence(self):
        for b in range(5):
            for episode in range(200):
                self.fixed.record_lesson(b,episode%self.sizes[b],(5,0,5),"000",b!=4)
        for p in self.fixed.plan(7999,40000).probabilities:
            self.assertAlmostEqual(p,.2)
        for t in [8000,20000,39999]:
            probs = self.fixed.plan(t,40000).probabilities
            self.assertAlmostEqual(probs[4],.02+.90*3/11)
            for p in probs[:4]:
                self.assertAlmostEqual(p,.02+.90*2/11)
            self.assertIsNone(self.fixed.revisit(3,Random(4)))

    def test_only_last_64_per_bucket_with_gain_eight(self):
        rng = Random(4031)
        history = [[] for _ in range(5)]
        for t in range(0,40000,40):
            d = self.tutor.plan(t,40000)
            evidence = [(sum(row[-64:]),len(row[-64:])) for row in history]
            self.assertEqual(d.evidence,tuple(evidence))
            weights = [exp(8*((n-w+8)/(n+16)-.5)) for w,n in evidence]
            if t>=8000:
                weights[4]*=1.5
            for p,x in zip(d.probabilities,weights):
                self.assertAlmostEqual(p,.02+.9*x/sum(weights))
                self.assertGreaterEqual(p,.02)
            self.assertIsNone(self.tutor.revisit(0,rng))
            b=rng.randrange(5)
            won=rng.random()>(.1+.2*b)
            history[b].append(won)
            self.tutor.record_lesson(b,0,(9,0,6),"021",won)
            self.assertEqual(d.evidence,tuple(evidence))
        self.assertTrue(all(len(row)>64 for row in history))

    def test_no_access_to_task_identity_or_commands(self):
        other = teacher_for("adaptive",self.trial["recipe"],self.sizes,{})
        for i in range(125):
            b = i%5
            self.tutor.record_lesson(b,2,(1,-1,1),"1",i%3!=1)
            other.record_lesson(b,7,(16,1,21),"01102020",i%3!=1)
            self.assertEqual(other.plan(8000+i,40000),self.tutor.plan(8000+i,40000))
