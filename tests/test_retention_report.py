"""Delivery tests on small synthetic tables, unrelated to any measured contrast."""
from base64 import b64encode
from contextlib import nullcontext, redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from zlib import compress

from autocurriculum.codec import canonical, fingerprint, hash_bytes
from autocurriculum.orders.inputs import Unknown
from autocurriculum.retention.catalogue import block, reduce_packet
from autocurriculum.retention.exports import emit, pp
from autocurriculum.retention.report import (DOWNLOADS, INDEX, MEMBERS, PAGE, delivery,
                                             publish, receipt, validate, verify_view)
from autocurriculum.support.codec import combine, separate

ROOT = Path(__file__).resolve().parents[1]


def guard():
    return None


def fixture():
    summary = {"evidence": {"masks": "example"}}
    diagnostic = {"title": "</script><script>new Error('should remain text')</script>"}
    info = dict(study="1149", schema=1, summary=summary, diagnostics=diagnostic,
                digests={"summary": fingerprint(summary), "diagnostics": fingerprint(diagnostic)})
    files = {name: b"event,count\na,3\n" for name in DOWNLOADS if name.endswith(".csv")}
    return delivery(ROOT, info, {"text": "刹车"}, files)


def reindex(files, key):
    index = json.loads(files[INDEX])
    index["outputs"][key] = receipt(files[key])
    files[INDEX] = canonical(index)+b"\n"


class PublicReport(TestCase):
    def test_archived_view_checks_recomputed_summary_and_source_template(self):
        files = fixture()
        current = json.loads(files["retention.json"])["summary"]
        verify_view(ROOT, files, current, guard)
        with self.assertRaisesRegex(Unknown, "statistical summary"):
            verify_view(ROOT, files, {}, guard)
        files[PAGE] += b"\n"
        reindex(files, PAGE)
        validate(files, guard)
        with self.assertRaisesRegex(Unknown, "template or asset"):
            verify_view(ROOT, files, current, guard)

    def test_csv_rounding_and_exact_integer(self):
        rows = [[3, "a,b", pp(1,3)], [201, "two", pp(-2,3)]]
        data = emit(["id", "name", "pp"], rows, guard)
        parsed = list(csv.reader(StringIO(data.decode())))
        self.assertEqual(parsed[1], ["3", "a,b", "33.333333333333"])
        self.assertEqual(parsed[2][-1], "-66.666666666667")
        self.assertNotIn(b"\r", data)
        with self.assertRaises(Unknown):
            emit(["x", "x"], rows, guard)
        with self.assertRaises(Unknown):
            emit(["x"], rows, guard)
        with self.assertRaises(Unknown):
            emit(["x"], [], guard)

    def test_script_escaping_and_offline_asset_graph(self):
        files = fixture()
        self.assertEqual(set(files), MEMBERS)
        validate(files, guard)
        page = files[PAGE]
        self.assertNotIn(b"@@", page)
        self.assertNotIn(b"<script>new Error", page)
        self.assertIn(b"connect-src 'none'", page)
        self.assertNotIn(b"<script src=", page)
        for key in ("catalogue", "downloads", "findings"):
            self.assertNotIn(b"<script>", block(page, key))
        with self.assertRaises(Unknown):
            block(page+page, "findings")

    def test_duplicate_damaged_and_resealed_items_are_not_downloadable(self):
        for key in ("retention_sc.csv", "retention.json", PAGE):
            files = fixture()
            if key == PAGE:
                files[PAGE] = files[PAGE].replace("刹车".encode(), b"repair")
            else:
                files[key] += b" "
            with self.assertRaises(Unknown):
                validate(files, guard)
            reindex(files, key)
            with self.assertRaises(Unknown):
                validate(files, guard)
        files = fixture()
        del files["retention_curves.csv"]
        with self.assertRaises(Unknown):
            validate(files, guard)

    def test_reduction_preserves_students_and_validates_input(self):
        histories = [b64encode(compress(bytes([255,255,255,3,j*8+1,0]),9)).decode("ascii")
                     for j in range(1,7)]
        stream = combine(histories)
        packet = dict(data=stream, sha=hash_bytes(stream.encode()))
        parts = ("live", "peer", "other")
        packed = reduce_packet(packet, parts, ("other", "live"))
        self.assertEqual(separate(packed["data"], 4), histories[4:]+histories[:2])
        with self.assertRaises(Unknown):
            reduce_packet({**packet, "data": stream[:-1]}, parts, ("live",))
        with self.assertRaises(Unknown):
            reduce_packet(packet, parts, ("invented",))
        for repeated in ((), ("live", "peer", "live")):
            with self.assertRaises(Unknown):
                reduce_packet(packet, parts, repeated)
        with self.assertRaises(Unknown):
            reduce_packet(packet, ("live", "live", "peer"), ("live",))

    def test_incomplete_folder_and_preservation_of_different_products(self):
        files = fixture()
        with TemporaryDirectory() as work, redirect_stdout(StringIO()):
            root = Path(work)
            timer = SimpleNamespace(root=root, check=guard, batch=nullcontext)
            folder = root/"report"
            with self.assertRaises(Unknown):
                publish(timer, folder, files, True)
            self.assertFalse(folder.exists())
            folder.mkdir()
            conflict = folder/"retention_splits.csv"
            conflict.write_bytes(b"earlier")
            with self.assertRaises(Unknown):
                publish(timer, folder, files, False)
            self.assertEqual(list(folder.iterdir()), [conflict])
            self.assertEqual(conflict.read_bytes(), b"earlier")
            fresh = root/"clean"
            publish(timer, fresh, files, False)
            times = {p.name:p.stat().st_mtime_ns for p in fresh.iterdir()}
            publish(timer, fresh, files, True)
            publish(timer, fresh, files, False)
            self.assertEqual({p.name:p.stat().st_mtime_ns for p in fresh.iterdir()}, times)

    def test_new_report_suffix_requires_both_studies(self):
        import run
        args = SimpleNamespace(run="009", sensitivity="010", original_only=False, from_study="orders",
                               minutes=7)
        with TemporaryDirectory() as work, patch.object(run, "ROOT", Path(work)):
            for item in ("1142/scores", "1143/scores", "1149/index",
                         *("1148/"+stage+"/index" for stage in ("audit","replay","analyze","uniform",
                                                                 "extension","history","fresh"))):
                target = Path(work)/"runs"/(item+".json")
                target.parent.mkdir(exist_ok=True, parents=True)
                if "fresh" in item:
                    self.assertEqual(run.report_sequence(args), ["orders"])
                target.touch()
            self.assertEqual(run.report_sequence(args), ["orders", "retention"])
            args.from_study = "retention"
            self.assertEqual(run.report_sequence(args), ["retention"])
            with patch("autocurriculum.retention.cli.main") as main:
                run.rebuild_stage("retention", args)
                main.assert_called_once_with(["report", "--minutes", "7"], run.STARTED)

    def test_cli_case_json_stdout_has_no_machine_banner(self):
        import run
        with (redirect_stdout(StringIO()) as buf, patch.object(run.os, "chdir"),
              patch.object(run.sys, "argv", ["run.py", "retention", "case", "--json"]),
              patch("autocurriculum.retention.cli.case_main", side_effect=lambda *_: print("{}"))):
            run.main()
            self.assertEqual(buf.getvalue(), "{}\n")

    def test_incomplete_retention_requests_have_failure_status_and_stderr(self):
        import run
        from autocurriculum.runtime import Pause
        for cmd, hint in ((["case","--json"],"Repeat"),(["report","--verify"],"Restart"),
                          (["replay","--verify"],"Repeat"),(["replay"],"--resume")):
            with (redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err,
                  patch("autocurriculum.retention.cli.main", side_effect=Pause("time limit")),
                  self.assertRaises(SystemExit) as caught):
                run.run_retention(cmd)
            self.assertEqual(caught.exception.code,75)
            self.assertEqual(out.getvalue(),"")
            self.assertIn(hint,err.getvalue())
        with (redirect_stderr(StringIO()), self.assertRaises(SystemExit) as caught,
              patch("autocurriculum.retention.cli.main", side_effect=KeyboardInterrupt)):
            run.run_retention(["summary"])
        self.assertEqual(caught.exception.code,130)
