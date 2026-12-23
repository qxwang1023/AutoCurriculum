"""R workflow barriers, including partially removed confirmation directories."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, write_json
from autocurriculum.practice import confirm


class SealTests(unittest.TestCase):
    def setUp(self):
        work=TemporaryDirectory(dir=ROOT,suffix=".tmp")
        self.addCleanup(work.cleanup)
        self.home=Path(work.name)
        self.timer=SimpleNamespace(root=self.home,between=lambda:None)
        self.meta=dict(jobs=["one"],identity="registered")

    def test_missing_lock_cannot_be_recreated_after_scoring(self):
        (self.home/"sealed").mkdir()
        with self.assertRaisesRegex(ValueError,"original complete training lock"):
            confirm.lock(self.timer,self.home,{},self.meta,create=True)

    def test_unlocked_score_rejected_before_loading_pools(self):
        with patch.object(confirm,"load_pool",side_effect=AssertionError("read a held-out start")):
            with self.assertRaisesRegex(ValueError,"original complete training lock"):
                confirm.score(self.timer,self.home,{},self.meta,{},None)

    def test_incomplete_audit_cannot_lock(self):
        for fields in (dict(steps=39999),dict(frames=20),dict(extra_steps=1),dict(files={})):
            data=dict(roster="registered",steps=40000,frames=21,files={"one":"digest"},extra_steps=0)
            data.update(fields)
            write_json(self.home/"audit.json",data)
            with patch.object(confirm,"preflight",return_value=None):
                with self.assertRaisesRegex(ValueError,"partial training audit"):
                    confirm.lock(self.timer,self.home,{},self.meta,create=True)
            self.assertFalse((self.home/"lock.json").exists())

    def test_no_missing_student_retraining_after_audit(self):
        (self.home/"checks").mkdir()
        with patch.object(confirm,"subjects",return_value=[("R01",1,"live",1,2)]), \
                patch.object(confirm,"receipt",return_value=None), \
                patch.object(confirm,"perform",side_effect=AssertionError("retrained")):
            with self.assertRaisesRegex(ValueError,"missing audited student"):
                confirm.train_all(self.timer,self.home,{},self.meta,{},None,True)

    def test_no_confirmation_proof_before_all_receipts(self):
        with self.assertRaisesRegex(ValueError,"finish training first"):
            confirm.audit(self.timer,self.home,{},self.meta,{},None)
