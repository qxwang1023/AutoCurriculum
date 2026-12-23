"""Decision equivalence, projection boundaries and paired timing arithmetic."""
from copy import deepcopy
from random import Random
from unittest import TestCase
from unittest.mock import patch

from autocurriculum.bridge_cost import arms, check_projection, compare, measure, summarize, timed
from autocurriculum.codec import ROOT, fingerprint, read_json
from autocurriculum.feedback.engine import train
from autocurriculum.feedback.rule_bridge import Rule as Bridge
from autocurriculum.feedback.rule_projected import Rule
from autocurriculum.training import learning_digest
from tools.bridge_cost import validate


def config():
    student = read_json(ROOT / "configs/multisplit.json")["student"]
    fuel = read_json(ROOT / "configs/practice/089.json")["fuel"]
    spec = read_json(ROOT / "configs/practice/106.json")["rule"]
    arm = dict(mode="live", fuel=fuel, rule=dict(spec, fuel=fuel))
    return dict(profile=[[.2]*5 for _ in range(6)], student=student, steps=12000,
                stride=100, random_floor=.1, arms=dict(live=arm))


class ProjectionTests(TestCase):
    def setUp(self):
        self.cfg = config()
        self.spec = self.cfg["arms"]["live"]["rule"]
        self.original = Bridge([8]*5, self.spec)
        self.fast = Rule([8]*5, self.spec)

    def observe(self, b, i, s, text, t, success=False):
        for teacher in (self.original, self.fast):
            teacher.observe(b, i, s, text, 0, success, t, 40000)

    def test_intermediate_before_launch_and_shared_cells(self):
        # Thrust 2 followed by a coast reaches (9,-1,9) from (10,-2,11).
        self.observe(1, 0, (10,-2,11), "20", 8000)
        self.assertIsNone(self.fast.starts[2][1])
        self.observe(2, 1, (9,-1,9), "1", 8002)
        self.observe(3, 7, (9,-1,10), "0", 8003)
        self.assertIs(self.fast.starts[2][1], self.fast.starts[3][7])
        self.assertEqual(self.fast.starts[2][1], [2])
        self.observe(2, 2, (9,-1,3), "0", 8004)
        self.assertIsNot(self.fast.starts[2][1], self.fast.starts[2][2])
        self.observe(4, 3, (9,-1,0), "0", 8005)
        check_projection(self.original, self.fast)
        self.fast.starts[3][7] = [2]
        with self.assertRaises(ValueError):
            check_projection(self.original, self.fast)

    def test_phase_uses_lesson_start_even_when_crossing_cut(self):
        self.observe(0, 1, (3,0,5), "011", 7999, True)
        self.assertIsNotNone(self.fast.bridge)
        self.assertTrue(self.fast.bridge.backed)
        self.assertEqual(self.fast.suggest(0, 8002, 40000, Random(82)),
                         self.original.suggest(0, 8002, 40000, Random(82)))
        self.assertIsNone(self.fast.bridge)
        check_projection(self.original, self.fast)
        with self.assertRaises(ValueError):
            self.fast.suggest(0, 7999, 40000, Random(82))
        with self.assertRaises(ValueError):
            self.fast.observe(0, 1, (3,0,5), "0", 0, False, 7999, 40000)

    def test_unseen_before_zero_and_ties_consume_all_random_draws(self):
        before, after = Random(277), Random(277)
        for i in range(9):
            chosen = self.fast.suggest(0, 8000+i, 40000, after)
            self.assertEqual(chosen, self.original.suggest(0, 8000+i, 40000, before))
            self.assertEqual(before.getstate(), after.getstate())
            self.assertEqual(chosen[2], [8, -1 if i < 8 else 0])
            if i < 8:
                self.observe(0, i, (2,0,8+i), "1", 8000+i)
        check_projection(self.original, self.fast)

    def test_bad_config_and_bad_thrust(self):
        for changed in (dict(focus="balanced"), dict(late="actions")):
            with self.assertRaises(ValueError):
                Rule([8]*5, dict(self.spec, **changed))
        with self.assertRaises(ValueError):
            self.fast.observe(0, 1, (3,0,5), "3", 0, False, 8001, 40000)

    def test_end_to_end_training_and_truncated_lessons(self):
        cfg = self.cfg
        pool = [[(j+2, -1, 9+b) for j in range(15)] for b in range(5)]
        old = train(cfg, pool, "live", 111, 454, lambda: None)[0]
        optimized = dict(cfg, arms={"live": arms(cfg)[1]})
        new = train(optimized, pool, "live", 111, 454, lambda: None)[0]
        self.assertEqual(old["decisions"], new["decisions"])
        self.assertEqual(learning_digest(old), learning_digest(new))
        counts = compare(cfg, pool, 454, old, lambda: None)
        self.assertGreater(counts["bridge"], 100)
        self.assertGreater(counts["coast"], 100)
        self.assertGreater(timed(cfg, arms(cfg)[1], pool, 454, old["records"]), 0)
        cut = deepcopy(old)
        cut["records"][-1][-1] = ""
        self.assertEqual(compare(cfg, pool, 454, cut, lambda: None)["censored"], 1)
        cut["records"][0][-1] = ""
        with self.assertRaises(ValueError):
            compare(cfg, pool, 454, cut, lambda: None)
        old["decisions"][-1][5][2] = -1
        with self.assertRaises(ValueError):
            compare(cfg, pool, 454, old, lambda: None)


class PairedTimingTests(TestCase):
    def test_counterbalance_includes_warmup(self):
        plan = read_json(ROOT / "configs/bridge-cost.json")
        for index in (0, 1):
            order = []
            def event(cfg, arm, *args):
                name = arm["rule"]["kind"]
                order.append(name)
                return 100 if name == "bridge" else 75
            with patch("autocurriculum.bridge_cost.timed", side_effect=event):
                pairs = measure(config(), None, 1, [], index, plan, lambda: None)
            self.assertEqual(pairs, [[100, 75]]*6)
            self.assertEqual(len(order), 14)
            self.assertEqual(order[2::2], (["bridge","projected"] if not index else ["projected","bridge"])*3)
            self.assertEqual(order[0], order[3])

    def test_thresholds_reject_partial_data_and_selective_gains(self):
        plan = read_json(ROOT / "configs/bridge-cost.json")
        rows = [dict(counts={"draws":4}, pairs_ns=[[200,150]]*6 if i%8==0 else []) for i in range(288)]
        for i in range(4):
            rows[8*i]["pairs_ns"] = [[100,105]]*6
        s = summarize(rows, plan)
        self.assertTrue(s["passed"])
        self.assertEqual(s["positive"], 32)
        self.assertEqual(s["by_order"], dict(reference_first=.25, projected_first=.25))
        for i in range(4,36):
            rows[8*i]["pairs_ns"] = [[100,90]]*6
        at_cut = summarize(rows, plan)
        self.assertTrue(at_cut["passed"])
        self.assertEqual(at_cut["reduction"]["median"], .1)
        rows[32]["pairs_ns"] = [[100,100]]*6
        self.assertFalse(summarize(rows, plan)["passed"])
        with self.assertRaises(ValueError):
            summarize(rows[:-1], plan)
        rows[32]["pairs_ns"] = [[100,100]]*5
        with self.assertRaises(ValueError):
            summarize(rows, plan)

    def test_proofs_bind_timings_to_training(self):
        counts = dict(draws=10, bridge=3, fresh=4, coast=3, changed=5)
        proof = dict(steps=100, frames=3, counts=counts)
        result = dict(counts=dict(counts, steps=100, frames=3, censored=0), pairs_ns=[])
        item = dict(result=result, input="digest", digest=fingerprint(result))
        self.assertIs(validate(item, "digest", proof, 0), result)
        for identity, n in (("wrong",0), ("digest",1)):
            with self.assertRaises(ValueError):
                validate(item, identity, proof, n)
        result["counts"]["changed"] += 1
        item["digest"] = fingerprint(result)
        with self.assertRaises(ValueError):
            validate(item, "digest", proof, 0)
