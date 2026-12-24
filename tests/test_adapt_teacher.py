"""The new reviewer must reconstruct every training cue without a policy query."""
from random import Random
from unittest import TestCase

from autocurriculum.adapt.audit_residual import Reviewer
from autocurriculum.feedback.rule_residual import Rule
from autocurriculum.feedback.rule_bridge import Rule as Bridge


def rule(condition="overtake", **opts):
    settings = dict(kind="residual", candidates=3, probability=.55, until=8000, focus="next",
                    alpha=.18, gamma=.97, condition=condition, gain=2,
                    fuel=dict(kind="energy", low=4, minimum=4, offset=2, height=4, speed=2, bias=1))
    return dict(settings, **opts)


class ResidualTests(TestCase):
    def test_no_observation_no_target(self):
        t = Rule([4]*5, rule())
        self.assertEqual(t.suggest(0, 10100, 40000, Random(5))[1], "unseen")
        self.assertFalse(t.values)
        self.assertFalse(t.last)
        with self.assertRaises(ValueError):
            Rule([4]*5, rule("guess"))

    def test_recorded_coast_gains_credit_only_after_new_evidence(self):
        t = Rule([4]*5, rule())
        # The first coast from (3,0,6) is followed by a crash.
        t.observe(0, 1, (3,0,6), "00", 0, False, 0, 40000)
        key = t.origin[0][1]
        self.assertEqual(t.target(key, 0), 0.)  # other actions at the successor are untried
        # A successful terminal action at the recorded successor changes the cue.
        t.observe(0, 2, (2,-1,6), "11", 0, True, 2, 40000)
        t.observe(0, 3, (1,-1,5), "1", 0, True, 4, 40000)
        t.observe(0, 2, (2,-1,6), "11", 0, True, 5, 40000)
        self.assertGreater(t.target(key, 0), 0.)
        self.assertFalse(t.prefer(key))  # ties select the first legal action
        t.values[key][1] = .001
        self.assertTrue(t.prefer(key))
        t.values[key][1] = .9
        self.assertFalse(t.prefer(key))

    def test_same_early_sampling_as_reference(self):
        spec = rule()
        a, b = Rule([4]*5, spec), Bridge([4]*5, spec)
        first, second = Random(226), Random(226)
        for n in range(200):
            self.assertEqual(a.suggest(2, n*3, 40000, first), b.suggest(2, n*3, 40000, second))
            for item in (a, b):
                item.observe(2, n % 4, (3,0,6+n%4), "011", 0, True, n*3, 40000)

    def test_masks_and_caps(self):
        t = Rule([4]*5, rule("burn", limit=2))
        for i in range(2):
            t.observe(1, 0, (1,-1,8), "1", 0, True, i, 40000)
            self.assertEqual(t.prefer(t.origin[1][0]), i == 0)

    def test_analyst_sees_completed_history_only(self):
        from autocurriculum.adapt.decoding import row_function
        from autocurriculum.feedback.learner import classifier
        fuel = dict(kind="empirical", cuts=[[14, -3, 8]])
        spec = rule(fuel=fuel)
        learner = Rule([4]*5, spec)
        self.assertEqual(learner.group(14, -3, 7), row_function(fuel)(14, -3, 7))
        self.assertEqual(learner.group(14, -3, 8), classifier(fuel)(14, -3, 8))
        self.assertEqual(set(learner.origin[0]), {None})
        learner.observe(2, 0, (3,0,6), "011", 0, True, 5000, 40000)
        self.assertEqual(sum(s is not None for row in learner.origin for s in row), 1)
