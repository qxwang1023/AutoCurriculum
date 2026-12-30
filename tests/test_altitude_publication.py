"""Temporary derived summaries, interruption boundaries, byte identity and conflicting writes."""

from contextlib import nullcontext, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import os
import unittest
from unittest.mock import patch

from autocurriculum.altitude.publication import (combine, envelope, install, paths, signed, stage,
                                               unwrap, validate)
from autocurriculum.runtime import Pause


class Stage(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.timer = SimpleNamespace(root=self.root, batch=nullcontext, check=lambda: None)
        self.store = SimpleNamespace(timer=self.timer, program=SimpleNamespace(previous=SimpleNamespace(
            study=SimpleNamespace(original=dict(profile=[])))))
        self.context = dict(study="example", token="1")
        self.metrics = {"NH": dict(cohort="NH", x=[1, 2]), "SH": dict(cohort="SH", x=[3])}
        self.guard = lambda: None

    def test_identity_binds_every_byte(self):
        expected = self.metrics["NH"]
        data = envelope(self.context, expected)
        self.assertEqual(unwrap(self.context, data), expected)
        for j in range(len(data)):
            raw = bytearray(data)
            raw[j] ^= 1
            with self.assertRaises((ValueError, UnicodeDecodeError)):
                unwrap(self.context, bytes(raw))
        with self.assertRaises(ValueError):
            unwrap(dict(study="example", token="2"), data)

    def test_install_never_replaces_and_rejects_overflow(self):
        file = paths(self.root)
        self.assertTrue(install(file, b"good", self.guard, 4))
        old = file.stat().st_mtime_ns
        self.assertFalse(install(file, b"good", self.guard, 4))
        for payload in (b"different", b"oops", b""):
            with self.assertRaises(ValueError):
                install(file, payload, self.guard, 4)
        self.assertEqual(file.stat().st_mtime_ns, old)
        self.assertEqual(file.read_bytes(), b"good")
        self.assertFalse(any(file.parent.glob("*.tmp")))

    def test_interrupted_write_is_not_an_accepted_report(self):
        target = paths(self.root, "NH")
        calls = 0

        def guard():
            nonlocal calls
            calls += 1
            if calls == 2:
                raise Pause("stop")

        with self.assertRaises(Pause):
            install(target, b"test", guard, 5)
        self.assertFalse(target.exists())
        saved = list(target.parent.glob("*.tmp"))
        self.assertEqual(len(saved), 1)
        self.assertTrue(install(target, b"test", self.guard, 5))
        self.assertEqual(saved[0].read_bytes(), b"test")

    def test_non_regular_target_and_bad_role(self):
        with self.assertRaises(ValueError):
            paths(self.root, "../other")
        file = paths(self.root)
        file.parent.mkdir()
        original = self.root / "earlier"
        original.write_bytes(b"identical")
        os.link(original, file)
        with self.assertRaises(ValueError):
            install(file, b"identical", self.guard, 10)
        with self.assertRaises(ValueError):
            stage(self.timer, self.context, "NH", self.metrics["SH"])

    def test_signed_analysis_rejects_corruption_or_half_a_panel(self):
        for inputs in ({"NH": self.metrics["NH"]}, {"SH": self.metrics["SH"]}, {}):
            with self.assertRaises(ValueError):
                validate(self.root, self.context, {}, signed(self.context, {}, inputs, []), [])
        correct = signed(self.context, {}, self.metrics, [])
        for raw in (correct+b"\n", correct.replace(b'"x":[1,2]', b'"x":[1,3]')):
            with self.assertRaises(ValueError):
                validate(self.root, self.context, {}, raw, [])

    def test_combine_resumes_after_final_install(self):
        here = "autocurriculum.altitude.publication."
        with patch(here+"identity", return_value=self.context), patch(
                here+"validate", side_effect=lambda _root, ctx, main, data, profile: json.loads(data)), \
                redirect_stdout(StringIO()):
            stage(self.timer, self.context, "NH", self.metrics["NH"])
            with self.assertRaises(ValueError):
                combine(self.store, self.context, {})
            self.assertFalse(paths(self.root).exists())
            stage(self.timer, self.context, "SH", self.metrics["SH"])

            def stop_after_one_removal():
                if paths(self.root).exists() and not paths(self.root, "NH").exists():
                    raise Pause("after one panel")

            self.timer.check = stop_after_one_removal
            with self.assertRaises(Pause):
                combine(self.store, self.context, {})
            self.assertFalse(paths(self.root, "NH").exists())
            self.assertTrue(paths(self.root, "SH").exists())
            self.timer.check = self.guard
            original = paths(self.root).read_bytes()
            self.assertEqual(combine(self.store, self.context, {})["panels"], self.metrics)
            self.assertEqual(combine(self.store, self.context, {})["panels"], self.metrics)
            self.assertFalse(paths(self.root, "SH").exists())
            stage(self.timer, self.context, "SH", dict(cohort="SH", x=[99]))
            with self.assertRaises(ValueError):
                combine(self.store, self.context, {})
            self.assertEqual(paths(self.root).read_bytes(), original)
            self.assertTrue(paths(self.root, "SH").exists())


if __name__ == "__main__":
    unittest.main()
