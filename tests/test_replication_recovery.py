"""Crash and restart the actual 1150 writers against isolated synthetic evidence."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, read_json
from autocurriculum.replication import workflow
from autocurriculum.replication.enrollment import PLAN as DESIGN, require
from autocurriculum.replication.evidence import (
    INDEX, PLAN, RESULT, SEQUENCE, TRAIN, VERIFY, Store, T, Y,
)
from autocurriculum.replication.practice import Gate
from autocurriculum.replication.protocol import Budget
from autocurriculum.runtime import Pause, exclusive, working_set_peak


class Guard(Budget):
    def check(self):
        if (ROOT / "STOP_REQUESTED").exists():
            raise Pause("STOP_REQUESTED preserved")
        super().check()


PRIMARY = Gate(.01, .01, .005, .005, .99, .01)
FIXED = Gate(.01, .01, .005, .005)


def digest(text):
    return sha256(("isolated fixture " + text).encode("ascii")).digest()


def fixture(study, name, *, reference=False, clock=False, progress=None):
    mark = digest(name+"clock" if clock else name)
    methods = ("clock",) if clock else ("live", "peer")
    return SimpleNamespace(name=name, digest=mark, receipt=lambda _: (mark, PRIMARY),
                           rows={k: [(name, i) for i in range(20)] for k in methods})


def pooled(live, other, limits, *, clock=False):
    require(len(live) == len(other) == len(set(live)) == 720 and live == other, "wrong coverage")
    return (FIXED if clock else PRIMARY), None


def fake_grades(store, training, *, clock=False):
    require(store.gate(clock=clock) == (FIXED if clock else PRIMARY), "not reconstructed")
    blob = digest(training.name + str(clock))
    cells = bytes((i + blob[i % 32]) % 36 for i in range(200))
    return SimpleNamespace(primary=lambda: blob+cells, digest=blob, fixed_counts=lambda: range(5))


def child(folder, switch):
    """Entry point only for the private test directory made below."""
    sandbox = Path(folder).resolve()
    require(sandbox.parent == ROOT and sandbox.name.startswith("test-1150-")
            and (sandbox / "synthetic").read_bytes() == digest("guard"), "not a test directory")
    budget = Guard(1, root=sandbox)
    replace = os.replace

    def exit_now(code):
        print("exiting", code, "peak", working_set_peak(), flush=True)
        os._exit(code)

    def rename(source, target):
        if switch == "flushed" and Path(target) == budget.folder / VERIFY:
            require(Path(source).read_bytes()[:4] == b"V150", "unflushed")
            exit_now(74)
        return replace(source, target)

    def saved(key):
        if switch == "practice" and key == T["NH02"]:
            exit_now(73)
        if switch == "stop" and key == T["NH03"]:
            (sandbox / "STOP_REQUESTED").write_bytes(b"test stop")
        if switch == "observation" and key == Y["NH27"]:
            exit_now(76)
        budget.check()

    log = SimpleNamespace(saved=saved, verified=lambda _: budget.check(), cost=None)
    try:
        with exclusive(sandbox):
            budget.begin()
            study = SimpleNamespace(plan=read_json(ROOT / DESIGN), timer=budget,
                                    identity=digest("synthetic program"))
            with budget.batch():
                store = Store(study)
            if PLAN not in store.data:
                workflow.initialize(store)
            with patch.object(workflow.Study, "open", return_value=study), \
                 patch.object(workflow, "reconstruct", fixture), \
                 patch.object(workflow, "matching", pooled), \
                 patch.object(workflow, "offline", fake_grades), patch.object(os, "replace", rename):
                for control in (False, True):
                    workflow.train(store, log, clock=control, resume=True)
                    workflow.verify(store, log, clock=control)
                    workflow.score(store, log, clock=control, resume=True)
                require(RESULT in store.data and INDEX in store.data, "incomplete recovery")
                store.unchanged()
    except Pause as stop:
        print(str(stop), flush=True)
        exit_now(75)
    print("complete", budget.new_bytes, budget.max_elapsed, working_set_peak(), flush=True)


def contents(directory):
    return {item.name: (item.read_bytes(), item.stat().st_mtime_ns)
            for item in (directory / "runs/1150").iterdir()}


class RecoveryTests(unittest.TestCase):
    def sandbox(self):
        tmp = TemporaryDirectory(dir=ROOT, prefix="test-1150-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "synthetic").write_bytes(digest("guard"))
        return root

    def execute(self, root, stage, expected):
        self.assertFalse((ROOT / "STOP_REQUESTED").exists())
        child_command = "from tests.test_replication_recovery import child; import sys; child(*sys.argv[1:])"
        result = subprocess.run([sys.executable, "-S", "-B", "-c", child_command, str(root), stage],
                                cwd=ROOT, capture_output=True, timeout=65, check=False,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        if expected == 75:
            self.assertIn(b"STOP_REQUESTED preserved", result.stdout)
        if expected == 0:
            self.assertIn(b"complete 15534 ", result.stdout)
        return contents(root)

    def test_interrupted_and_uninterrupted_files_are_byte_identical(self):
        whole = self.execute(self.sandbox(), "complete", 0)
        folder = self.sandbox()
        early = self.execute(folder, "practice", 73)
        self.assertEqual(set(early), {PLAN, T["NH01"], T["NH02"]})
        paused = self.execute(folder, "stop", 75)
        self.assertEqual(set(paused)-set(early), {T["NH03"]})
        self.assertEqual(paused, self.execute(folder, "blocked", 75))
        marker = folder / "STOP_REQUESTED"
        self.assertEqual(marker.read_bytes(), b"test stop")
        # A mock operator acknowledges the isolated test switch. Never touch the project's switch.
        marker.rename(folder / "acknowledged")
        pending = self.execute(folder, "flushed", 74)
        temporary = "."+VERIFY+".tmp"
        self.assertIn(TRAIN, pending)
        self.assertNotIn(VERIFY, pending)
        self.assertIn(temporary, pending)
        self.assertFalse(set(pending) & set(Y.values()))
        partial = self.execute(folder, "observation", 76)
        self.assertEqual(pending[temporary], partial[VERIFY])
        self.assertIn(Y["NH27"], partial)
        self.assertNotIn(Y["NH28"], partial)
        self.assertNotIn(INDEX, partial)
        finished = self.execute(folder, "continue", 0)
        for before in (early, paused, partial):
            self.assertEqual(before, {k: finished[k] for k in before})
        self.assertEqual(set(finished), set(SEQUENCE))
        self.assertEqual({k: v[0] for k, v in whole.items()}, {k: v[0] for k, v in finished.items()})
        self.assertEqual(finished, self.execute(folder, "unchanged", 0))


if __name__ == "__main__":
    unittest.main()
