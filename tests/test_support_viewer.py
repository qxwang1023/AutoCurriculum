"""Smoke checks for the standalone bilingual viewer without any evaluation outcomes."""
from base64 import b64decode
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unittest
import zlib

from autocurriculum.support.report import viewer


ROOT = Path(__file__).resolve().parents[1]


class Index(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.external = []
        self.scripts = 0
        self.skip = False
        self.language = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if "href" in a:
            self.links.append(a["href"])
        for key in ("src", "href", "action"):
            if a.get(key, "").startswith(("http:", "https:", "//")):
                self.external.append(a[key])
        if tag == "script":
            self.scripts += 1
        if tag == "a" and a.get("href") == "#flight":
            self.skip = True
        if tag == "html" and a.get("lang") == "zh-CN":
            self.language = True


def render():
    fields = ("number", "methods", "table", "match", "tests", "effects", "verdict", "cases",
              "deletion", "by_split", "lessons", "diagnostics")
    panel = {key: {} for key in fields}
    data = dict(downloads=["support_primary.csv"], title="</script><img src=invalid>&", panels={"SH": panel, "SC": panel})
    files = {"support_primary.csv": "Δ,m\r\n1,2\r\n".encode(), "support.json": b"{}\n"}
    return viewer(ROOT, data, {"SH": {}, "SC": {}}, files).decode("utf8")


class ExplorerTests(unittest.TestCase):
    def test_local_references_and_ids(self):
        page = render()
        structure = Index()
        structure.feed(page)
        self.assertEqual(len(structure.ids), len(set(structure.ids)))
        self.assertTrue(structure.skip and structure.language)
        for link in structure.links:
            if link.startswith("#"):
                self.assertIn(link[1:], structure.ids)
        self.assertFalse(structure.external)
        self.assertEqual(structure.scripts, 2)
        self.assertNotIn("@@", page)
        for key in ("play", "sideA", "sideB", "moment", "checkpoint", "window", "practiceUnit", "menu",
                    "supportNote", "scorePanel", "teachingArm", "downloads", "language", "contribution",
                    "pricing", "priceNote", "pairedLaunch"):
            self.assertIn(key, structure.ids)
        for disallowed in ("fetch(", "XMLHttpRequest(", "localStorage", "sessionStorage", "navigator.sendBeacon"):
            self.assertNotIn(disallowed, page)

    def test_payload_escapes_script_endings(self):
        page = render()
        self.assertNotIn("<img src=invalid>", page)
        content = re.search('<script id="payload" type="application/json">(.*?)</script>', page).group(1)
        parsed = json.loads(content)
        self.assertEqual(parsed["title"], "</script><img src=invalid>&")
        self.assertEqual(set(parsed["replay"]), {"SH", "SC"})
        self.assertIn("diagnostics", parsed["panels"]["SH"])

    def test_embedded_downloads_are_exact(self):
        page = render()
        payload = json.loads(page.split('<script id="payload" type="application/json">')[1].split("</script>")[0])
        unpacked = {k: zlib.decompress(b64decode(data, validate=True))
                    for k, data in payload["attachments"].items()}
        self.assertEqual(unpacked, {"support_primary.csv": "Δ,m\r\n1,2\r\n".encode(), "support.json": b"{}\n"})

    def test_all_resources_named(self):
        page = render()
        for name in ["support.json", "support_ready.json"]+[
                "support_"+part+".csv" for part in ("students", "curves", "evidence", "errors", "turns",
                "launches", "buckets", "primary", "splits", "timeline", "ablation", "candidates", "practice",
                "training")]:
            self.assertIn('"'+name+'"', page)
        self.assertIn("Math.max(0,h+w)", page)


if __name__ == "__main__":
    unittest.main()
