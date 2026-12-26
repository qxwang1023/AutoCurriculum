"""Distinct panels, ordinary sampling and two-launch conditioning."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from autocurriculum.codec import ROOT, read_json
from autocurriculum.pools import build
from autocurriculum.precision.registration import COUNTS
from autocurriculum.support import registry as reg


class SupportAssignment(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.base = reg.settings(ROOT)
        cls.enroll = reg.roster(cls.plan)

    def test_no_seed_collision_or_cross_panel_student(self):
        used = set()
        for number in ("044", "082", "122", "1000", "1050"):
            for row in read_json(ROOT / "runs" / number / "manifest.json")["splits"].values():
                used.update([row["seed"], *row["seeds"]])
        self.assertEqual(len(self.enroll), 76)
        for block, (count, size) in reg.BLOCKS.items():
            for i in range(count):
                name = f"{block}{i+1:02}"
                seed, students = self.enroll[name]
                self.assertEqual(len(students), size)
                self.assertEqual(len({seed, *students}), size+1)
                self.assertTrue(used.isdisjoint([seed, *students]))
                used.update([seed, *students])

    def test_conditioning_only_changes_bottom_bucket_in_stress(self):
        for name, (seed, _) in self.enroll.items():
            actual = reg.assignment(name, seed)
            original = build(seed)
            self.assertEqual({k: list(map(len, g)) for k, g in actual.items()}, COUNTS)
            if not name.startswith("SC"):
                self.assertEqual(original, actual)
                continue
            for role in original:
                self.assertEqual(original[role][:4], actual[role][:4])
                self.assertEqual(actual[role][4], sorted(actual[role][4]))
                for target in reg.CHALLENGE:
                    self.assertEqual(target in actual[role][4], role == "sealed")
            self.assertEqual({s for pool in original.values() for s in pool[4]},
                             {s for pool in actual.values() for s in pool[4]})

    def test_forbidden_probes_denied_before_file_access(self):
        mapping = {"splits": self.enroll}
        with patch.object(reg, "checked", side_effect=AssertionError("probe read")):
            for name in self.enroll:
                blocked = ["dev"] if name.startswith(reg.CONFIRM) else ["sealed", "shift"]
                for role in [*blocked, "spare"]:
                    with self.assertRaises(ValueError):
                        reg.pools(ROOT, mapping, name, role)

    def test_previous_exposure_thresholds_and_budget(self):
        self.assertEqual(self.plan["match"], dict(max_mean_tv=.03, max_gap=.015,
                                                 min_overlap=.97, max_task_tv=.03))
        self.assertEqual(self.base["random_floor"], .1)
        self.assertEqual(self.base["steps"], 40000)
        self.assertEqual(self.plan["cap"], 65000000)
        self.assertEqual(len(set(tuple(x) for x in self.plan["primary"])), 16)
        self.assertEqual(len(set(tuple(x) for x in self.plan["stress_tests"])), 4)

    def test_report_requires_both_panels(self):
        import run
        from types import SimpleNamespace
        args = SimpleNamespace(run="009", sensitivity="010", original_only=False, from_study="original")
        with TemporaryDirectory(dir=ROOT) as scratch, patch.object(run, "ROOT", Path(scratch)):
            for n in ("1142", "1143"):
                f = run.ROOT / "runs" / n / "scores.json"
                f.parent.mkdir(parents=True)
                f.touch()
                self.assertEqual("support" in run.report_sequence(args), n == "1143")
            args.from_study = "support"
            self.assertEqual(run.report_sequence(args), ["support"])
