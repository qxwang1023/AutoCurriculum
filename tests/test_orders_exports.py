"""Presentation checks use no archived outcomes or training jobs."""
import csv
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from autocurriculum.orders.atlas import link
from autocurriculum.orders.exports import table
from autocurriculum.codec import canonical, fingerprint, hash_bytes
from autocurriculum.orders.report import MEMBERS, literal, render, store, validate_delivery

ROOT = Path(__file__).resolve().parents[1]


class ReportIntegrity(unittest.TestCase):
    def fixture(self):
        projection = {"state": "synthetic <test>"}
        analysis = {"test": [1,2,3]}
        data = {"analysis":analysis, "digest":fingerprint(analysis), "seals":{"fixture":"ok"},
                "catalogue":{"digest":fingerprint(projection)}}
        contents = {name:b"key,value\nx,1\n" for name in MEMBERS}
        contents["orders.json"] = canonical(data)+b"\n"
        contents["orders.html"] = render(ROOT,data,projection,contents)
        return self.reindex(contents)

    @staticmethod
    def reindex(contents):
        body = json.loads(contents["orders.json"])
        info = {k:dict(sha256=hash_bytes(v),bytes=len(v)) for k,v in contents.items() if k in MEMBERS}
        contents["orders_index.json"] = canonical(dict(study="1148",outputs=info,
                                                     results=body["digest"],seals=body["seals"]))+b"\n"
        return contents

    def test_stale_summary_and_embedded_policy_are_distinct_errors(self):
        files = self.fixture()
        validate_delivery(files,lambda:None)
        summary = json.loads(files["orders.json"])
        summary["note"] = "new field"
        files["orders.json"] = canonical(summary)+b"\n"
        with self.assertRaisesRegex(ValueError,"stale receipt orders.json"):
            validate_delivery(files,lambda:None)
        self.reindex(files)
        with self.assertRaisesRegex(ValueError,"embedded findings"):
            validate_delivery(files,lambda:None)
        files["orders.html"] = render(ROOT,summary,{"state":"different"},files)
        with self.assertRaisesRegex(ValueError,"policy catalogue"):
            validate_delivery(self.reindex(files),lambda:None)
        del files["orders_splits.csv"]
        with self.assertRaisesRegex(ValueError,"incomplete delivery"):
            validate_delivery(self.reindex(files),lambda:None)

    def test_stale_download_and_trailing_deflate_are_rejected(self):
        from base64 import b64encode
        import zlib
        data = self.fixture()
        data["orders_curves.csv"] += b"x,2\n"
        with self.assertRaisesRegex(ValueError,"stale embedded download"):
            validate_delivery(self.reindex(data),lambda:None)
        data = self.fixture()
        raw = zlib.compress(data["orders_curves.csv"],9)
        data["orders.html"] = data["orders.html"].replace(b64encode(raw), b64encode(raw+b"x"), 1)
        with self.assertRaisesRegex(ValueError,"invalid embedded payload"):
            validate_delivery(self.reindex(data),lambda:None)

    def test_delivery_is_resumable_and_never_replaces_a_conflict(self):
        data = self.fixture()
        with TemporaryDirectory(dir=ROOT) as work, redirect_stdout(StringIO()):
            clock = SimpleNamespace(root=Path(work),batch=nullcontext,check=lambda:None)
            folder = Path(work)/"report"
            folder.mkdir()
            existing = folder/"orders_index.json"
            existing.write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError,"preserve differing output"):
                store(clock,folder,data,False)
            self.assertEqual(list(folder.iterdir()),[existing])
            self.assertEqual(existing.read_bytes(),b"unexpected")
            partial = Path(work)/"partial"
            partial.mkdir()
            completed = partial/"orders_cases.csv"
            completed.write_bytes(data[completed.name])
            before = completed.stat().st_mtime_ns
            with self.assertRaisesRegex(ValueError,"missing report member"):
                store(clock,partial,data,True)
            self.assertEqual(list(partial.iterdir()),[completed])
            store(clock,partial,data,False)
            store(clock,partial,data,True)
            self.assertEqual(completed.stat().st_mtime_ns,before)
            self.assertEqual({p.name:p.read_bytes() for p in partial.iterdir()},data)

    def test_original_dispatch_requires_complete_indices_and_reuses_clock(self):
        import run
        args = SimpleNamespace(run="009", sensitivity="010", original_only=False, from_study="orders",
                               minutes=10)
        with TemporaryDirectory(dir=ROOT) as work, patch.object(run, "ROOT", Path(work)):
            for name in ("1142/scores", "1143/scores",
                         *(f"1148/{part}/index" for part in ("audit", "replay", "analyze", "uniform",
                                                            "extension", "history"))):
                with self.assertRaises(ValueError):
                    run.report_sequence(args)
                data = Path(work)/"runs"/(name+".json")
                data.parent.mkdir(parents=True, exist_ok=True)
                data.touch()
            self.assertEqual(run.report_sequence(args), ["orders"])
            args.from_study = "support"
            self.assertEqual(run.report_sequence(args), ["support", "orders"])
            with patch("autocurriculum.orders.cli.main") as reader:
                run.rebuild_stage("orders", args)
                reader.assert_called_once_with(["report", "--minutes", "10"], run.STARTED)

    def test_escape_text_and_render(self):
        hostile = {"text": "α</script><script>forbidden()"}
        safe = literal(hostile)
        self.assertNotIn("<script>", safe)
        import json
        self.assertEqual(json.loads(safe), hostile)
        document = render(ROOT, {"test": hostile}, {}, self.fixture()).decode("utf-8")
        self.assertIn('id="catalogue">{}</script>', document)
        self.assertIn("connect-src 'none'", document)
        self.assertNotIn("forbidden()</script>", document)
        self.assertNotIn("@@", document)
        self.assertNotIn("fetch(", document)
        self.assertNotIn('src="http', document)

    def test_reproducible_csv_zero_blank_and_exact_order(self):
        rows = [["order", "effect", "interval"], ["012", 0, None], ["201", -1, "[0,1]"]]
        raw = table(rows)
        self.assertEqual(raw, b'order,effect,interval\n012,0,\n201,-1,"[0,1]"\n')
        self.assertEqual(list(csv.reader(raw.decode().splitlines()))[1], ["012", "0", ""])
        with self.assertRaises(ValueError):
            table([["a", "b"], [1]])

    def test_relative_case_links(self):
        self.assertEqual(link("SH36", "prior", 12345, 4, 0, "tie", "021"),
                         "orders.html#split=SH36&arm=prior&seed=12345&b=5&i=0&frame=20&scope=tie&order=021")
