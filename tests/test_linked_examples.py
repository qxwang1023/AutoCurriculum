"""A valid path can still open the wrong student or the wrong launch."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit

from tools.sync_precision import example_table

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (2232271975, 2324588833)
STATES = [[12, 1, 6], [14, -3, 7]]


class LinkConstructionTests(unittest.TestCase):
    def setUp(self):
        # Reverse both orderings so a hard-coded ID or student position cannot pass.
        self.data = {"config": {"splits": {"Z01": SEEDS[::-1]}}}
        self.scene = {"starts": [[4, *xyz] for xyz in STATES[::-1]],
                      "students": [{key: {"flags": ["00"] * 20 + [flags]}
                                    for key, flags in zip(("live", "yoked", "clock"), outcomes)}
                                   for outcomes in (("10", "01", "01"), ("01", "10", "01"))]}

    def test_coordinates_and_seed_define_the_link(self):
        lines = example_table(self.data, self.scene, False).splitlines()
        self.assertIn("[Live wins](report/precision.html?lang=en&split=Z01&seed=2232271975&task=1&cp=20#starts)", lines[2])
        self.assertIn("[Peer wins](report/precision.html?lang=en&split=Z01&seed=2232271975&task=0&cp=20#starts)", lines[3])
        self.assertTrue(lines[2].endswith("|2/2|"))
        self.assertTrue(lines[3].endswith("|0/2|"))

    def test_missing_duplicate_or_tied_example_is_not_labeled_a_win(self):
        for starts in (self.scene["starts"][:1], self.scene["starts"] * 2):
            with self.assertRaisesRegex(ValueError, "example launch"):
                example_table(self.data, dict(self.scene, starts=starts), True)
        scene = deepcopy(self.scene)
        scene["students"][0]["live"]["flags"][20] = "01"
        with self.assertRaisesRegex(ValueError, "opposite outcomes"):
            example_table(self.data, scene, True)


@unittest.skipUnless((ROOT / "runs/123/scores.json").is_file(), "requires the published Z score index")
class PublishedLinksTests(unittest.TestCase):
    def test_every_link_matches_original_held_out_observation(self):
        registration = json.loads((ROOT / "runs/122/manifest.json").read_bytes())["splits"]["Z01"]
        launches = (ROOT / "runs/122/Z01/sealed.json").read_bytes()
        self.assertEqual(sha256(launches).hexdigest(), registration["files"]["sealed"])
        starts = [xyz for bucket in json.loads(launches) for xyz in bucket]
        roster = registration["seeds"]
        scores = json.loads((ROOT / "runs/123/scores.json").read_bytes())
        recorded = {}
        for seed in SEEDS:
            first = 2 * (roster.index(seed) // 2)
            job = f"Z01-{roster[first]}-{roster[first + 1]}"
            compressed = (ROOT / "runs/123/sealed" / (job + ".json.gz")).read_bytes()
            self.assertEqual(sha256(compressed).hexdigest(), scores["files"][job])
            saved = json.loads(gzip.decompress(compressed))
            self.assertEqual(saved["lock"], scores["lock"])
            for row in saved["results"]:
                if row["seed"] == seed:
                    final = row["curve"][-1]
                    self.assertEqual(final["step"], 40000)
                    recorded[seed, row["method"]] = "".join(final["bits"])

        for name in ("README.md", "README.zh-CN.md", "docs/precision-findings.md"):
            with self.subTest(file=name):
                doc = ROOT / name
                text = doc.read_text(encoding="utf8")
                table = text.split("<!-- precision-examples-begin -->")[1].split("<!-- precision-examples-end -->")[0]
                heading, _, *lines = [line.strip("|").split("|") for line in table.strip().splitlines()]
                self.assertEqual(tuple(map(int, heading[1:3])), SEEDS)
                self.assertEqual(len(lines), 2)
                zh = "zh-CN" in name
                for xyz, row in zip(STATES, lines):
                    self.assertEqual([int(k) for k in row[0].split("/")], xyz)
                    self.assertEqual(len(row), 4)
                    fixed = 0
                    for seed, cell in zip(SEEDS, row[1:3]):
                        label, target = re.fullmatch(r"\[(.+?)\]\((.+?)\)", cell).groups()
                        url = urlsplit(target)
                        self.assertFalse(url.scheme or url.netloc)
                        self.assertEqual((doc.parent / url.path).resolve(), ROOT / "report/precision.html")
                        self.assertEqual(url.fragment, "starts")
                        expected = dict(split=["Z01"], seed=[str(seed)], cp=["20"], task=[str(starts.index(xyz))])
                        if not zh:
                            expected["lang"] = ["en"]
                        query = parse_qs(url.query, keep_blank_values=True, strict_parsing=True)
                        self.assertEqual(query, expected)
                        index = int(query["task"][0])
                        live, peer, clock = (recorded[seed, m][index] for m in ("live", "yoked", "clock"))
                        self.assertEqual({live, peer}, {"1", "0"})
                        labels = ("同伴胜出", "实时胜出") if zh else ("Peer wins", "Live wins")
                        self.assertEqual(label, labels[int(live)])
                        fixed += int(clock)
                    self.assertEqual(row[-1], f"{fixed}/2")
