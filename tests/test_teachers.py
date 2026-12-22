import json
from pathlib import Path
from random import Random
import unittest

from autocurriculum.teachers import REGISTRY, make, choose, uniform

CFG = json.loads((Path(__file__).resolve().parents[1]/"configs/pilot.json").read_text(encoding="utf-8"))
SIZES = [6, 4, 3, 2, 1]


def new(name, **kw):
    return make(name, SIZES, {**CFG["teacher"], **kw})


class TeacherTests(unittest.TestCase):
    def test_bucket_and_task_uniform_are_different(self):
        self.assertEqual(new("uniform").plan(0, 50).probabilities, (0.2,) * 5)
        self.assertEqual(new("task").plan(0, 50).probabilities, tuple(k / 16 for k in SIZES))

    def test_fixed_uses_elapsed_steps(self):
        t = new("fixed")
        for step, expect in [(0, 0), (19, 0), (20, 1), (39, 1), (40, 2), (79, 3), (80, 4), (100, 4)]:
            self.assertEqual(t.plan(step, 100).probabilities[expect], 1.0)
        for _ in range(50):
            t.record(2, True)
        self.assertEqual(t.plan(45, 100).probabilities[2], 1.0)

    def test_rolling_moves_only_after_window(self):
        t = new("rolling", window=4)
        for _ in range(3):
            t.record(0, True)
        self.assertEqual(t.index, 0)
        t.record(0, False)
        self.assertEqual(t.index, 1)
        self.assertEqual(len(t.history), 0)
        for _ in range(4):
            t.record(1, False)
        self.assertEqual(t.index, 0)

    def test_round_robin_then_uniform_fallback(self):
        t = new("progress", window=2, warm_each=1)
        for i in range(5):
            self.assertEqual(t.plan(3*i, 80).probabilities[i], 1.0)
            t.record(i, False)
        plan = t.plan(16, 80)
        self.assertEqual(plan.rule, "insufficient")
        self.assertEqual(plan.probabilities, uniform(5))

    def test_preview_separates_gate_and_off_bucket_outcomes(self):
        t = new("preview", window=4, preview_mix=0.2)
        p, _, _ = t.plan(0, 200)
        self.assertAlmostEqual(p[0], 0.84)
        self.assertAlmostEqual(p[4], 0.04)
        for _ in range(20):
            t.record(3, True)
        self.assertEqual(t.index, 0)
        self.assertEqual(len(t.history), 0)
        for _ in range(4):
            t.record(0, True)
        self.assertEqual(t.index, 1)
        self.assertAlmostEqual(t.plan(50, 200).probabilities[1], 0.84)

    def test_nonoverlap_loss_and_gain(self):
        for name in ("progress", "positive", "middle", "no_review"):
            t = new(name, window=2, warm_each=1)
            for i, outcomes in enumerate(["0011", "1100", "1111", "0101", "0000"]):
                for value in outcomes:
                    t.record(i, bool(int(value)))
            p, _, windows = t.plan(300, 600)
            self.assertEqual(windows, ((0, 2), (2, 0), (2, 2), (1, 1), (0, 0)))
            if name == "positive":
                self.assertEqual(p[1], p[2])
            elif name == "middle":
                self.assertGreater(p[3], p[0])
            else:
                self.assertGreater(p[0], p[1])
                self.assertGreater(p[1], p[2])
            if name == "no_review":
                self.assertLess(p[4], 0.02)
            else:
                self.assertGreaterEqual(min(p), 0.02)

    def test_probabilities_and_floor(self):
        rng = Random(24)
        for name in REGISTRY:
            t = new(name, window=4, warm_each=2)
            for i in range(500):
                p, rule, _ = t.plan(i, 500)
                self.assertAlmostEqual(sum(p), 1)
                self.assertTrue(all(0 <= x <= 1 for x in p))
                if name in {"progress", "positive", "middle"} and rule != "warm":
                    self.assertGreaterEqual(min(p), 0.02)
                b = choose(p, rng)
                self.assertGreater(p[b], 0)
                t.record(b, rng.random() < 0.4)

    def test_persistent_errors_prioritized(self):
        t = new("deficit", window=4, warm_each=1)
        for b in range(5):
            for _ in range(8):
                t.record(b, b < 4)
        p, _, _ = t.plan(160, 600)
        self.assertGreater(p[4], p[0])
        self.assertGreaterEqual(min(p), 0.02)
