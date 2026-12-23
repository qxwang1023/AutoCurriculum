"""Protect receipt boundaries with synthetic storage fixtures inside the project."""
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest import TestCase

from autocurriculum.codec import ROOT, fingerprint, hash_file, read_json, write_json
from autocurriculum.feedback.files import RAW_LIMIT, StudyBudget
from autocurriculum.precision.run import paths, persist, read_scores
from autocurriculum.runtime import Pause


class PrecisionRecoveryTests(TestCase):
    def setUp(self):
        (ROOT / ".work").mkdir(exist_ok=True)
        temp = TemporaryDirectory(dir=ROOT / ".work")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "runs/123"
        self.key = "Z01-11-12"
        self.meta = {"identity":"a"*64}
        self.rows = [{"slot":i} for i in range(6)]
        self.timer = StudyBudget(1, self.root)
        self.timer.between()

    def save(self, hook=None):
        return persist(self.folder,self.meta,self.key,self.rows,[[1,.1,1.2]]*6,
                       perf_counter(),self.timer,hook)

    def test_incomplete_batch_requires_identical_bytes(self):
        def stop(key):
            self.assertEqual(key,self.key)
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.save(stop)
        raw, receipt = paths(self.folder,self.key)
        self.assertTrue(raw.exists())
        self.assertFalse(receipt.exists())
        before = hash_file(raw),raw.stat().st_mtime_ns
        self.rows[0]["slot"] = 99
        with self.assertRaisesRegex(ValueError,"differs"):
            self.save()
        self.assertFalse(receipt.exists())
        self.rows[0]["slot"] = 0
        stored = self.save()
        self.assertEqual(stored, read_json(receipt))
        self.assertEqual(stored["digest"],fingerprint(self.rows))
        self.assertEqual(before,(hash_file(raw),raw.stat().st_mtime_ns))

    def test_stop_is_preserved_and_completed_receipt_survives(self):
        flag = self.root/"STOP_REQUESTED"
        expected = self.save(lambda k:flag.touch())
        with self.assertRaisesRegex(Pause,"STOP_REQUESTED"):
            self.timer.between()
        self.assertTrue(flag.exists())
        self.assertEqual(read_json(paths(self.folder,self.key)[1]),expected)

    def test_budget_refuses_new_bytes_before_creation(self):
        self.timer.used_bytes = RAW_LIMIT-5
        with self.assertRaisesRegex(Pause,"storage"):
            self.save()
        self.assertFalse(any(p.exists() for p in paths(self.folder,self.key)))

    def test_closed_session_does_not_inherit_historical_deadline(self):
        past = (datetime.now().astimezone()-timedelta(seconds=60)).isoformat()
        state = self.root/"STATE.json"
        write_json(state,dict(deadline=past,status="active"))
        with self.assertRaisesRegex(Pause,"budget|boundary"):
            StudyBudget(1,self.root,allow_acceptance=True).between()
        write_json(state,dict(deadline=past,status="closed"))
        StudyBudget(1,self.root).between()

    def test_score_record_requires_complete_original_dyad_and_lock(self):
        file = self.folder/"sealed"/(self.key+".json.gz")
        def save(rows):
            return write_json(file,dict(lock="fixed",key=self.key,results=rows,digest=fingerprint(rows)))
        sha = save(self.rows)
        self.assertEqual(read_scores(file,"fixed",self.key,sha),self.rows)
        with self.assertRaises(ValueError):
            read_scores(file,"other",self.key)
        with self.assertRaises(ValueError):
            read_scores(file,"fixed","Z02-22-23")
        save(self.rows[:-1])
        with self.assertRaises(ValueError):
            read_scores(file,"fixed",self.key)
        save(list(reversed(self.rows)))
        with self.assertRaisesRegex(ValueError,"different"):
            read_scores(file,"fixed",self.key,sha)
