"""Disclosure and tie breaking for audited training examples."""
from pathlib import Path
from types import SimpleNamespace
import unittest

from autocurriculum.codec import read_json
from autocurriculum.feedback.classroom import Classroom
from autocurriculum.support.lesson import Observer, describe, reduced
from tools.support_blind import guard


ROOT = Path(__file__).resolve().parents[1]


class LessonTests(unittest.TestCase):
    def test_unknown_origin_stays_anonymous(self):
        observer = SimpleNamespace(by_origin=[{}], early=False)
        entry = (12, -1, "unseen")
        info = describe(observer, {}, 0, entry)
        self.assertEqual(info, dict(index=12, cost=-1, base=-1, known=False, cue="unseen"))
        self.assertEqual(reduced(observer, 0, entry), -1)

    def test_surrogate_draw_and_menu(self):
        base = read_json(ROOT/"runs/1042/config.json")
        rule = read_json(ROOT/"configs/support/1124.json")["rule"]
        base["arms"]["live"]["rule"] = dict(rule, fuel=base["arms"]["live"]["fuel"])
        sizes = [26]*5
        teacher = Classroom(base, base["arms"]["live"], sizes, 31)
        recorder = Observer(base, ("SD01", 1, "live", 31, 2), sizes)
        for k in range(1350):
            spent = 2*k if k < 500 else 8000+2*k
            decision = teacher.draw(spent)
            _, b, i = decision[:3]
            start = [1, 1, 4+i%10]
            teacher.observe(b, i, start, "00", 0, True, spent)
            recorder(decision, start, "00", 0, "soft")
        self.assertEqual(recorder.draws, 1350)
        self.assertGreater(recorder.decisions, 0)
        self.assertEqual(recorder.replaced, 0)
        self.assertIn("uniform", recorder.examples)
        example = recorder.examples["coverage"]
        self.assertEqual(len(example["menu"]), 24)
        self.assertEqual(example["index"], min(example["menu"], key=lambda x: x["cost"])["index"])
        self.assertTrue(all(not e["known"] or e["origin"][0] == 1 for e in example["menu"]))

    def test_guard_only_affects_instrumented_run_files(self):
        live = []
        allowed = ROOT/"runs/1101/config.json"
        denied = ROOT/"runs/1100/shift.json"
        hook = guard(ROOT, live, {allowed})
        hook("open", (str(denied),))
        live.append(True)
        hook("open", (str(allowed),))
        with self.assertRaises(ValueError):
            hook("open", (str(denied),))
        live.clear()
        hook("open", (str(denied),))


if __name__ == "__main__":
    unittest.main()
