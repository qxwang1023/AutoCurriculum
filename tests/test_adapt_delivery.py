"""Replay packet integrity, local presentation and reproducible downloads."""
from base64 import b64decode
import csv
from html.parser import HTMLParser
from io import BytesIO
import json
import re
from unittest import TestCase
from zipfile import ZipFile

from autocurriculum.adapt.atlas import restore
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import ROOT, hash_bytes, hash_file, read_json
from autocurriculum.precision.policies import pack
from tools.verify_atlas import check_trace, lookup, unpack_independently


class Presentation(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.scripts = {}
        self.active = None
        self.external = []

    def handle_starttag(self, name, attrs):
        props = dict(attrs)
        if "id" in props:
            if props["id"] in self.ids:
                raise ValueError("duplicate id "+props["id"])
            self.ids.add(props["id"])
        if name == "script":
            self.active = props.get("id", "code")
            self.scripts[self.active] = []
        for attr in ("src", "href"):
            if props.get(attr, "").startswith(("http:", "https:", "//", "file:", "/")):
                self.external.append(props[attr])

    def handle_endtag(self, name):
        if name == "script":
            self.active = None

    def handle_data(self, text):
        if self.active is not None:
            self.scripts[self.active].append(text)


class IndependentCodec(TestCase):
    def test_every_mask_and_compact_jump(self):
        states = [(2, 0, 2), (8, -1, 5), (30, -15, 3)]
        frames = []
        for j in range(21):
            q = []
            if j:
                for h, v, group in states:
                    mask = 1+(j-1) % 7
                    q.append([h, v, group]+[float(bool(mask & (1 << k))) for k in range(3)])
            frames.append(dict(step=j*2000, q=q))
        strips = unpack_independently(pack(frames))
        self.assertEqual(len(strips), 3)
        for line in strips.values():
            self.assertEqual(list(line), [0]+[i%7+1 for i in range(20)])
        get = lookup(strips, {(8, -1): 9})
        self.assertEqual(get(8, -1, 9, 4), 4)
        self.assertEqual(get(8, -1, 8, 4), 0)
        self.assertEqual(get(2, 0, 2, 0), 0)

    def test_verified_trace_rejects_changed_annotation(self):
        get = lambda h, v, f, k: 1 if h == 2 else 6
        self.assertFalse(check_trace(get, [2, 0, 2], 12, "1101/6", "1", "01"))
        for entry in ("1101", "1001/6", "1101/2", "1101/66"):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                check_trace(get, [2, 0, 2], 12, entry, "1", "01")

    def test_template_has_all_targets(self):
        folder = ROOT/"web/adapt"
        template = (folder/"index.html").read_text(encoding="utf8")
        parser = Presentation()
        parser.feed(template)
        self.assertFalse(parser.external)
        required = {"SKY", "PAD", "LANDER", "CSS", "JS", "DATA", "FLIGHTS", "SAMPLES", "WINDOW", "COURSE", "BUNDLE"}
        self.assertCountEqual(re.findall(r"@@([A-Z]+)@@", template), required)
        for source in folder.glob("*.js"):
            code = source.read_text(encoding="utf8")
            self.assertNotRegex(code, r"\b(?:fetch|XMLHttpRequest|WebSocket)\s*\(")
            targets = set(re.findall(r'(?:\$|bind|show|html|table|select|slider)\("([\w-]+)"\s*[,)]', code))
            self.assertFalse(targets-parser.ids, (source.name, targets-parser.ids))


class PublishedEvidence(TestCase):
    def setUp(self):
        self.dest = ROOT/"report"
        if not (self.dest/"adapt.html").is_file():
            self.skipTest("requires the rebuilt LH page")
        self.timer = SeriesBudget(3, allow_acceptance=True)
        self.timer.between()
        self.view = read_json(self.dest/"adapt.json")

    def test_page_and_all_embedded_downloads(self):
        parser = Presentation()
        parser.feed((self.dest/"adapt.html").read_text(encoding="utf8"))
        parser.close()
        self.assertFalse(parser.external)
        sources = {k: "".join(v) for k, v in parser.scripts.items()}
        self.assertEqual(json.loads(sources["data"]), self.view)
        course = json.loads(sources["courseData"])
        self.assertEqual(course, read_json(ROOT/"runs/1042/course.json"))
        self.assertEqual(course["learning"], self.view["lesson"]["learning"])
        packet = json.loads(sources["flights"])
        self.assertEqual(packet, read_json(self.dest/"adapt_flights.json"))
        self.assertEqual(packet["source"], hash_file(ROOT/"runs/1042/scores.json"))
        if "adapt_window.json" in self.view["exports"]:
            self.assertEqual(json.loads(sources["windowData"]), read_json(self.dest/"adapt_window.json"))
        else:
            self.assertIsNone(json.loads(sources["windowData"]))
        self.timer.between()
        with ZipFile(BytesIO(b64decode(sources["bundle"], validate=True))) as archive:
            exports = self.view["exports"]
            self.assertCountEqual(archive.namelist(), (set(exports)-{"adapt_flights.json"})|{"adapt.json"})
            for name in archive.namelist():
                self.timer.between()
                self.assertEqual(hash_bytes(archive.read(name)), hash_file(self.dest/name), name)
        samples = json.loads(sources["examples"])
        cases = self.view["flights"]["examples"]
        for name, case in cases.items():
            self.timer.between()
            group = restore(packet["streams"][case["split"]])[case["slot"]]
            self.assertEqual(samples[name], [[f.split()[case["task"]] for f in s] for s in group])

    def test_raw_export_sizes_and_counts(self):
        n = {"summary": 7, "primary": 12, "students": 8064, "partitions": 252, "exposure": 444,
             "transfers": 2304, "curves": 147, "practice": 140, "lesson": 8,
             "launches": 7*len(self.view["launches"]),
             "origins": 7*self.view["origins"]["states"], "exclude": 12*self.view["origins"]["states"],
             "errors": sum(sum(t["counts"].values()) for t in self.view["analysis"]["table"].values())}
        if "adapt_differences.csv" in self.view["exports"]:
            n["differences"] = sum(map(len, self.view["flights"]["differences"].values()))
        if "adapt_window.json" in self.view["exports"]:
            n.update(window_students=2880, window_pairs=1152, window_tapes=1728, window_summary=10, window_curves=105)
        for label, rows in n.items():
            self.timer.between()
            with (self.dest/("adapt_"+label+".csv")).open(encoding="utf8", newline="") as f:
                reader = csv.reader(f)
                header = next(reader)
                self.assertEqual(len(header), len(set(header)))
                count = 0
                for line in reader:
                    self.assertEqual(len(line), len(header))
                    count += 1
                self.assertEqual(count, rows, label)

    def test_pairing_counts_include_all_attempts(self):
        atlas = self.view["flights"]
        self.assertEqual(atlas["count"], 5927040)
        for pair, counts in atlas["paired"].items():
            self.assertEqual(sum(counts.get(k, 0) for k in ("won", "lost", "both", "neither")), 1152*355)
            for k in ("won", "lost"):
                for suffix in ("_", "_other_"):
                    self.assertEqual(sum(counts.get(k+suffix+m, 0) for m in ("unvisited", "strict", "tie")),
                                     counts.get(k, 0), pair)
        for m, c in atlas["first"].items():
            self.assertEqual(c["b5"], 1152*35)
            self.assertLessEqual(c["b5_unique_success"], c["b5_success"])
            self.assertLessEqual(atlas["unique"][m], self.view["analysis"]["table"][m]["end"]["mean"]+1e-12)
