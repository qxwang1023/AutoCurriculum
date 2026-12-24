"""Check sign thresholds, multiple comparisons and matching independently."""
from fractions import Fraction
from unittest import TestCase

from autocurriculum.adapt.statistics import PRIMARY, TEACHERS, decisions, validate
from autocurriculum.codec import ROOT, read_json
from autocurriculum.feedback.inference import interval
from autocurriculum.feedback.metrics import balance
from autocurriculum.adapt.registration import roster


class MatchingTests(TestCase):
    def test_two_metrics_and_two_controls_required(self):
        effects = {}
        for a, b, k in PRIMARY:
            effects.setdefault(a+"-"+b, {})[k] = dict(verdict="gain")
        checks = {a+"-"+b: dict(adequate=True) for a, b in TEACHERS}
        self.assertEqual(set(decisions(effects, checks).values()), {"gain"})
        effects["live-peer"]["end"]["verdict"] = "unresolved"
        effects["clock-cut"]["strict"]["verdict"] = "loss"
        checks["joint-shadow"]["adequate"] = False
        result = decisions(effects, checks)
        self.assertEqual(result["feedback_089"], "unresolved")
        self.assertEqual(result["live-clock"], "gain")
        self.assertEqual(result["feedback_cut"], "unmatched")
        self.assertEqual(result["joint-cut"], "gain")
        self.assertEqual(result["fuel"], "unresolved")

    def test_positive_count_and_strict_lower_limit(self):
        plan = dict(resamples=4, intervals=[[0,3],[0,3]], positive_splits=27)
        vals = {i: Fraction(int(i < 26), 500) for i in range(36)}
        draws = [list(range(36))]*4
        result = interval(vals, draws, plan, True)
        self.assertGreater(result["adjusted_low"], 0)
        self.assertEqual(result["verdict"], "unresolved")
        vals[26] = Fraction(1, 500)
        self.assertEqual(interval(vals, draws, plan, True)["verdict"], "gain")
        self.assertEqual(interval({i: -x for i, x in vals.items()}, draws, plan, True)["verdict"], "loss")
        draws[0] = [35]*36
        self.assertEqual(interval(vals, draws, plan, True)["verdict"], "unresolved")

    def test_donor_and_share_gate_are_separate(self):
        plan = read_json(ROOT/"configs/adapt.json")
        flat = [.2]*5
        ref = dict(n=1, step_windows=[flat]*20, draw_windows=[flat]*20, draw_share=flat, step_share=flat)
        peer = [dict(overlap=.97, task_tv=.03, padded=0, unused=2)]
        self.assertTrue(balance(ref, ref, plan["match"], peer)["adequate"])
        peer[0]["overlap"] = .969
        self.assertFalse(balance(ref, ref, plan["match"], peer)["adequate"])
        other = dict(ref, step_share=[.216, .184, .2, .2, .2])
        self.assertFalse(balance(ref, other, plan["match"])["adequate"])
        other = dict(ref, draw_windows=[[.24, .16, .2, .2, .2]]*20)
        self.assertFalse(balance(ref, other, plan["match"])["adequate"])

    def test_no_other_comparisons_or_missing_pairs(self):
        plan = read_json(ROOT/"configs/adapt.json")
        splits = {k: ids for k, seed, ids in roster(plan) if k.startswith("LH")}
        cfg = dict(panel="LH", splits=splits, order=plan["methods"])
        peers = {key: [dict(split=s, seed=i) for s, ids in splits.items() for i in ids]
                 for key in ("peer", "shadow")}
        validate(plan, cfg, peers)
        with self.assertRaises(ValueError):
            validate(dict(plan, primary=plan["primary"][:-1]), cfg, peers)
        peers["shadow"].pop()
        with self.assertRaises(ValueError):
            validate(plan, cfg, peers)
