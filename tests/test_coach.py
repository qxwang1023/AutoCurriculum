"""Exact decision replay has no timing assertions or dependencies on saved runs."""
from copy import deepcopy
from random import Random
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, read_json
from autocurriculum.coach import Cached, Reference, compare
from autocurriculum.multi.engine import train
from autocurriculum.training import learning_digest
from tools.teacher_cost import measure, summary, validate


def config():
    return read_json(ROOT / "configs/design/031.json")


def record(policy, bucket, outcome):
    policy.record_lesson(bucket, 0, (1, 0, 0), "0", outcome)


class TeacherCacheTests(unittest.TestCase):
    def test_all_2145_bucket_counts_in_both_phases(self):
        settings = config()["recipe"]
        cells = set()
        for lost in range(65):
            ref, fast = Reference([1]*5, settings), Cached([1]*5, settings)
            for i in range(65):
                cells.add((ref.wins[4], len(ref.queue[4])))
                for t in (7999, 8000):
                    self.assertEqual(ref.plan(t, 40000), fast.plan(t, 40000))
                if i < 64:
                    record(ref, 4, i >= lost)
                    record(fast, 4, i >= lost)
        self.assertEqual(len(cells), 2145)

    def test_oldest_bit_still_rotates_on_a_cache_hit(self):
        teacher = Cached([1]*5, config()["recipe"])
        first = teacher.plan(0, 40000)
        for win in [True, False] + [True]*62:
            record(teacher, 1, win)
        before = teacher.plan(250, 40000)
        record(teacher, 1, True)
        self.assertIs(before, teacher.plan(260, 40000))
        record(teacher, 1, True)
        after = teacher.plan(270, 40000)
        self.assertEqual(after.evidence[1], (64, 64))
        self.assertEqual(before.evidence[1], (63, 64))
        self.assertEqual(first.evidence, ((0, 0),)*5)
        self.assertGreater(teacher.plan(8000, 40000).probabilities[4], after.probabilities[4])

    def test_randomized_windows_and_no_feedback(self):
        rng = Random(98)
        for variant in ("recipe", "control"):
            settings = config()[variant]
            settings["window"] = 9
            settings["schedule"][0][-1] = 3
            old, fast = Reference([2]*5, settings), Cached([2]*5, settings)
            for t in range(1777):
                b, won = rng.randrange(5), rng.random() > .41
                record(old, b, won)
                record(fast, b, won)
                if t % 3:
                    self.assertEqual(fast.plan(t, 1777), old.plan(t, 1777))

    def test_training_and_inspector_agree_even_when_last_lesson_is_cut(self):
        common = read_json(ROOT / "configs/multisplit.json")
        recipe = config()["recipe"]
        cfg = dict(student=common["student"], teacher=common["teacher"], steps=503,
                   stride=1, methods={"paired": recipe})
        pool = [[(10+i, -1, 8), (i+2, 0, 4)] for i in range(5)]
        raw, _ = train(cfg, pool, "paired", 17)
        optimized = deepcopy(cfg)
        optimized["methods"]["paired"]["family"] = "cached"
        copy, _ = train(optimized, pool, "paired", 17)
        self.assertEqual(learning_digest(copy), learning_digest(raw))
        self.assertEqual(raw["decisions"], copy["decisions"])
        counts, sample = compare(raw, pool, recipe, lambda: None, at=503)
        self.assertEqual(counts["frames"], 504)
        self.assertEqual(sample["end"], 503)
        self.assertEqual(counts["censored"], 1)
        self.assertEqual(sample["decision"].evidence, raw["decisions"][-1][-1])
        _, first = compare(raw, pool, recipe, lambda: None, at=0)
        self.assertEqual(first["start"], 0)
        self.assertEqual(first["decision"].evidence, ((0, 0),)*5)
        with self.assertRaisesRegex(ValueError, "outside"):
            compare(raw, pool, recipe, lambda: None, at=504)
        copy["decisions"][2][4] += 1e-10
        with self.assertRaisesRegex(ValueError, "different saved decision"):
            compare(copy, pool, recipe, lambda: None)
        raw["records"][2][1] = 1 - raw["records"][2][1]
        with self.assertRaisesRegex(ValueError, "different task"):
            compare(raw, pool, recipe, lambda: None)


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.settings = read_json(ROOT / "configs/teacher-cost.json")["timing"]

    def test_alternation_and_unmeasured_pair(self):
        for index in (0, 1):
            calls = []
            def fake(teacher, *args):
                calls.append(teacher)
                return 10 if teacher is Reference else 7
            with patch("tools.teacher_cost.timed", side_effect=fake):
                self.assertEqual(measure(index, {}, [], {}, self.settings, lambda: None), [[10, 7]]*6)
            self.assertEqual(len(calls), 14)
            first = Reference if index == 0 else Cached
            self.assertIs(calls[2], first)
            self.assertEqual(calls[2::2].count(Reference), 3)
            self.assertEqual(calls[3::2].count(Reference), 3)

    def test_each_history_has_one_vote(self):
        def row(time):
            return dict(pairs_ns=[[10, time]]*5 + [[10, 999]], counts=dict(steps=40000))
        ok = [row(7)]*21 + [row(14)]*3
        report = summary(ok, self.settings)
        self.assertTrue(report["passed"])
        self.assertEqual(report["positive"], 21)
        self.assertAlmostEqual(report["reduction"]["median"], .3)
        self.assertFalse(summary([row(7)]*20 + [row(14)]*4, self.settings)["passed"])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            summary(ok[:-1], self.settings)
        with self.assertRaisesRegex(ValueError, "damaged"):
            validate(dict(source={}, digest="bad", result=row(7)), {}, 6)
