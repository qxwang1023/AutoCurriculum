"""Offline rendering, immutable publication and independent corruption checks."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from autocurriculum.codec import canonical, hash_bytes
from autocurriculum.replication import report
from autocurriculum.replication.enrollment import Invalid
from autocurriculum.replication.evidence import INDEX


def guard():
    return None


def files():
    example = {"program": "01"*32, "enrollment": "ab"*32, "registration": "1"*40,
               "primary": {"evidence": {INDEX: "cd"*32}}, "clock": None,
               "fraction": [-(2**63)-1, 2**127+3], "note": "Δ 软着陆"}
    result = {key: b"split,number\nfixture,-7\n" for key in report.READERS}
    result[report.FINDINGS] = canonical(example)+b"\n"
    return result


def template(root):
    folder = root / "web/replication"
    folder.mkdir(parents=True)
    (root / "web/orders").mkdir()
    content = []
    for name in (*report.ASSETS, *report.SHARED):
        content.append("@@"+name+"@@")
        loc = (root/"web/orders") if name in report.SHARED else folder
        (loc/name).write_bytes(b"/* fixture */")
    for name in ("findings", "downloads"):
        content.extend([f'<meta name="{name}-sha256" content="@@{name}_sha@@">',
                        f'<script type="application/json" id="{name}">@@{name}@@</script>'])
    (folder/"page.html").write_bytes("\n".join(content).encode("ascii"))


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root/"report"
        self.timer = SimpleNamespace(root=self.root, batch=nullcontext, check=guard)
        template(self.root)
        self.output = report.delivery(self.root, files(), guard)

    def test_exact_large_numbers_utf8_and_csv(self):
        report.validate(self.output, guard)
        self.assertIn(str(2**127+3).encode("ascii"), self.output[report.PAGE])
        self.assertIn("软着陆".encode(), self.output[report.PAGE])
        self.assertIn(b"fixture,-7", self.output[report.PAGE])
        self.assertNotIn(b"@@", self.output[report.PAGE])
        self.assertEqual(len(self.output), 13)

    def test_detect_inconsistent_data_even_if_page_hash_updated(self):
        outputs = self.output.copy()
        for old, new in ((b"fixture,-7", b"fixture,-8"), (b"fraction", b"quotient")):
            with self.subTest(old=old):
                original = self.output[report.PAGE]
                outputs[report.PAGE] = original.replace(old, new, 1)
                outputs[report.MANIFEST] = self.output[report.MANIFEST].replace(
                    hash_bytes(original).encode(), hash_bytes(outputs[report.PAGE]).encode())
                with self.assertRaisesRegex(Invalid, "integrity"):
                    report.validate(outputs, guard)

    def test_refuse_unknown_member_or_unsafe_template(self):
        invalid = dict(files(), extra=b"x")
        with self.assertRaises(Invalid):
            report.delivery(self.root, invalid, guard)
        (self.root/"web/replication/math.js").write_bytes(b"</ScriPT>")
        with self.assertRaises(Invalid):
            report.delivery(self.root, files(), guard)
        with self.assertRaises(Invalid):
            report.safe_folder(self.root, self.root/"../sibling")
        self.folder.mkdir()
        (self.folder/"replication_extra.csv").touch()
        with self.assertRaises(Invalid):
            report.safe_folder(self.root, self.folder)

    def test_verify_only_and_interruption_preserve_all_existing_bytes(self):
        def run(check):
            report.publish(self.timer, self.folder, self.output, check)

        with self.assertRaises(Invalid):
            run(True)
        self.assertFalse(self.folder.exists())
        self.folder.mkdir()
        temp = self.folder/".replication.html.tmp"
        temp.write_bytes(b"interrupted")
        with self.assertRaises(Invalid):
            run(False)
        self.assertEqual([temp], list(self.folder.iterdir()))
        self.assertEqual(temp.read_bytes(), b"interrupted")
        temp.unlink()
        run(False)
        before = {p.name: p.stat().st_mtime_ns for p in self.folder.iterdir()}
        run(True)
        run(False)
        self.assertEqual(before, {p.name: p.stat().st_mtime_ns for p in self.folder.iterdir()})
        (self.folder/report.MANIFEST).write_bytes(b"changed")
        with self.assertRaises(Invalid):
            run(False)
        self.assertEqual((self.folder/report.MANIFEST).read_bytes(), b"changed")
