"""Checks for self-contained data, accessible controls and trace fidelity."""
from html.parser import HTMLParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.audit import audit_flight
from autocurriculum.codec import ROOT, atomic, read_json
from autocurriculum.report import build_report, render
from autocurriculum.replays import CASES
from autocurriculum.runtime import Budget, Pause
from autocurriculum.tables import publish


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.identifiers = []
        self.external = []
        self.binding = ""
        self.in_data = False
        self.sliders = []
        self.references = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "id" in fields:
            self.identifiers.append(fields["id"])
        if fields.get("id") == "data" and fields.get("type") == "application/json":
            self.in_data = True
        for attr in ("href", "src", "xlink:href"):
            if attr in fields:
                if fields[attr].startswith("#"):
                    self.references.append(fields[attr][1:])
                else:
                    self.external.append(fields[attr])
        if tag == "input" and fields.get("type") == "range":
            self.sliders.append(fields["id"])

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_data = False

    def handle_data(self, data):
        if self.in_data:
            self.binding += data


class ReportSafety(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root/"report"
        self.old = {"seeds.csv": b"old scores", "index.html": b"old page"}
        for name, value in self.old.items():
            atomic(self.out/name, value)

    def intact(self):
        self.assertEqual({f.name: f.read_bytes() for f in self.out.iterdir()}, self.old)

    def test_late_stop_keeps_previous_page_and_tables(self):
        def request_stop(path, value):
            atomic(path, value)
            (self.root/"STOP_REQUESTED").touch()
        files = {"seeds.csv": b"new scores", "index.html": b"new page"}
        with patch("autocurriculum.tables.atomic", side_effect=request_stop):
            with self.assertRaisesRegex(Pause, "STOP_REQUESTED"):
                publish(self.out, {}, files, Budget(1, self.root))
        self.assertTrue((self.root/"STOP_REQUESTED").exists())
        self.intact()

    def test_replay_failure_does_not_publish_new_tables(self):
        prepared = (dict(main={},alternate={}), {"seeds.csv": b"new scores"})
        with patch("autocurriculum.report.prepare_tables", return_value=prepared), \
             patch("autocurriculum.report.build_replays", side_effect=ValueError("bad playback")):
            with self.assertRaisesRegex(ValueError, "bad playback"):
                build_report(root=self.root)
        self.intact()


class Template(unittest.TestCase):
    def test_inline_only_and_escaping(self):
        hostile = dict(value="</script><script>not part of a program</script>")
        doc = render(hostile, ROOT/"web").decode("utf-8")
        self.assertNotIn("@@", doc)
        page = Page()
        page.feed(doc)
        self.assertEqual(page.external, [])
        self.assertEqual(json.loads(page.binding), hostile)
        self.assertEqual(len(page.identifiers), len(set(page.identifiers)), "duplicate inline SVG or HTML ID")
        self.assertTrue(set(page.references) <= set(page.identifiers))
        self.assertIn("checkpoint", page.sliders)


@unittest.skipUnless((ROOT/"report/index.html").exists(), "build python run.py report to check shipped results")
class PublishedPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = Page()
        page.feed((ROOT/"report/index.html").read_text(encoding="utf-8"))
        cls.payload = json.loads(page.binding)

    def test_summary_binding(self):
        table = read_json(ROOT/"report/summary.json")
        for key in ("main", "alternate", "sensitivity", "breakdown"):
            self.assertEqual(self.payload[key], table[key])
        self.assertEqual(self.payload["diagnostics"], read_json(ROOT/"report/diagnostics.json"))
        self.assertEqual(render(self.payload, ROOT/"web"), (ROOT/"report/index.html").read_bytes())

    def test_all_four_case_traces(self):
        cases = self.payload["replay"]["cases"]
        self.assertEqual([tuple(t["state"]) for t in cases], list(CASES))
        students = self.payload["replay"]["students"]
        self.assertEqual(len(students), 10)
        count = 0
        for by_seed in students.values():
            self.assertEqual(len(by_seed), 16)
            for student in by_seed.values():
                for i, rows in enumerate(student["flights"]):
                    self.assertEqual(len(rows), 21)
                    state = cases[i]["state"]
                    for seq in rows + [d[1] for d in student["draws"][i]]:
                        # The independent audit requires a matching, affordable, terminal outcome.
                        for outcome in ("soft", "crash", "escape", "timeout"):
                            try:
                                audit_flight(state, seq, outcome)
                                break
                            except ValueError:
                                continue
                        else:
                            self.fail((state, seq))
                    count += len(rows)
        self.assertEqual(count, 13440)
        s = students["progress"]["503"]
        self.assertEqual(s["flights"][0][-1], "0001102202")
        self.assertEqual(s["draws"][0][-1], [35157, "0001102202", "progress", 0.230566038, [16,18]])
        self.assertNotEqual(s["flights"][2][1], s["flights"][2][3])

    def test_matched_failure_examples(self):
        diags = self.payload["diagnostics"]
        self.assertEqual(diags["target"]["state"], [4,1,2])
        for kind, successes in (("original",0),("partial",63)):
            cases = [v for group in diags[kind]["examples"].values() for v in group]
            self.assertEqual(sum(v["won"] for v in cases),successes)
            self.assertEqual(len(cases),64)
            for row in cases:
                audit_flight(diags["target"]["state"], row["actions"], "soft" if row["won"] else "crash")
