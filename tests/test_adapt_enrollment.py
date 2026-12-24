"""Confirmation entry and registration guards without scoring a single launch."""
from unittest import TestCase

from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.design import configure
from autocurriculum.adapt.registration import load_pool, registered
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.run import develop
from autocurriculum.codec import ROOT, read_json
from autocurriculum.precision.run import groups


class ConfirmationGuards(TestCase):
    def test_separate_controlled_stages_are_required(self):
        with self.assertRaisesRegex(ValueError, "separate"):
            develop(None, "1042", resume=True)

    def test_separate_assignment_roles(self):
        if not (ROOT/"runs/1000/manifest.json").is_file():
            self.skipTest("requires registered assignment")
        _, _, registration = registered(ROOT)
        for name, role in (("LH01", "dev"), ("LT01", "sealed"), ("LF01", "shift")):
            with self.assertRaisesRegex(ValueError, "role"):
                load_pool(ROOT, registration, name, role)

    def test_both_control_pairs_and_identical_student_settings(self):
        if not (ROOT/"runs/1041/choice.json").is_file():
            self.skipTest("requires frozen validation")
        cfg, plan, data = configure(ROOT, "1042")
        self.assertEqual(len(list(groups(cfg))), 576)
        self.assertEqual(cfg["order"], plan["methods"])
        self.assertEqual(len(cfg["binding"]), 2)
        arms = cfg["arms"]
        self.assertEqual(arms["cut"]["fuel"], cfg["binding"]["1011"]["fuel"])
        for a, b, c in (("live", "peer", "clock"), ("joint", "shadow", "cut")):
            self.assertEqual(arms[b]["donor"], a)
            self.assertEqual(arms[a]["fuel"], arms[b]["fuel"])
            self.assertEqual(arms[c]["fuel"], arms[b]["fuel"])
            self.assertEqual(arms[a]["fuel"], arms[a]["rule"]["fuel"])
        self.assertEqual({k: v for k, v in arms["joint"]["rule"].items() if k != "fuel"},
                         {k: v for k, v in arms["live"]["rule"].items() if k != "fuel"})
        selected = read_json(ROOT/"runs/1041/choice.json")["winner"]
        self.assertEqual(cfg["binding"][selected]["rule"],
                         {k: v for k, v in arms["live"]["rule"].items() if k != "fuel"})

    def test_archived_confirmation_manifest(self):
        if not (ROOT/"runs/1042/manifest.json").is_file():
            self.skipTest("requires enrolled confirmation")
        timer = SeriesBudget(2, allow_acceptance=True)
        _, cfg, _, meta, _ = open_trial(timer, "1042")
        self.assertEqual(len(meta["jobs"]), 576)
        self.assertEqual(len(set(meta["jobs"])), 576)
        self.assertEqual(cfg["panel"], "LH")
        for name in ("efficient", "validation", "audit_residual", "statistics", "decode_empirical", "score"):
            self.assertIn("adapt/"+name, meta["sources"])
