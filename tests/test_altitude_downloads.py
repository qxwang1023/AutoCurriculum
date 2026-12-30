"""Boundary and adversarial examples for the independent reader of the offline bundle."""

from copy import deepcopy
from decimal import Decimal, localcontext
from fractions import Fraction
from io import StringIO
import csv
from random import Random
import unittest

from autocurriculum.altitude import render, tables
from autocurriculum.codec import canonical, fingerprint
from tools import altitude_downloads as audit


class Shares(unittest.TestCase):
    def test_half_even_boundaries_and_negative_zero(self):
        d = 200_000_000_000
        for n, label in ((1, "0.000000000"), (3, "0.000000002"), (5, "0.000000002"),
                         (7, "0.000000004"), (d-1, "100.000000000"), (d, "100.000000000")):
            self.assertEqual(audit.pct(n, d, sign=True), "+"+label)
            self.assertEqual(audit.pct(-n, d), "-"+label)
        self.assertEqual(audit.pct(0, d, sign=True), "0.000000000")
        for n, value in ((0, 0), (1, -1), (2, 1), (None, 1), (True, 1), (1, True)):
            with self.assertRaises(ValueError):
                audit.pct(n, value)

    def test_integer_and_decimal_paths(self):
        rng = Random(3403)
        with localcontext() as context:
            context.prec = 96
            for d in (1, 3, 720, 150336000, 2**53+1, 10**45+3):
                for _ in range(150):
                    n = rng.randrange(-d, d+1)
                    s = f"{Decimal(100*n)/d:.9f}"
                    self.assertEqual(audit.pct(n, d), s)
                    self.assertEqual(tables.percent(n, d), s)

    def test_signs_and_missing_cells(self):
        def read(obj):
            buf = StringIO(newline="")
            writer = csv.writer(buf, lineterminator="\n")
            writer.writerow(tables.ESTIMATE)
            writer.writerow(tables.estimate(obj))
            return list(csv.DictReader(StringIO(buf.getvalue())))[0]

        actual = dict(denominator=10,live=0,peer=1,delta=-1,signs=[0,35,1],interval=[-2,0])
        row = read(actual)
        audit.stat(row, actual)
        for key in row:
            with self.assertRaises(ValueError):
                audit.stat({**row, key:"X"}, actual)
        missing = dict(unavailable="empty_bucket")
        absent = read(missing)
        audit.stat(absent, missing)
        with self.assertRaises(ValueError):
            audit.stat({**absent, "denominator":"0"}, missing)

    def test_csv_rejects_unsafe_rows_and_noncanonical_boundaries(self):
        header = ",".join(audit.COLUMNS["curves"].split()).encode()+b"\n"
        line = b"NH,live,20,0,0,1,0,0,0,1,1,1,0,0,0\n"
        self.assertEqual(audit.read_csv("curves", header+line)[0]["P012"], "1")
        for value in (b"=a", b"\t1", b"-1+2", b"@bad", b" +1", b"+12", b"'1", b"x,x", b'"SH"'):
            with self.assertRaises(ValueError):
                audit.read_csv("curves", header+line.replace(b"NH", value))
        for value in (header, header+line[:-1], header+line+b"\n", b"\r\n"+header+line, header+line[:-3]+b"\n"):
            with self.assertRaises(ValueError):
                audit.read_csv("curves", value)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.keyed(audit.read_csv("curves", header+line+line), "cohort arm step")


class PairedDownloads(unittest.TestCase):
    def test_margins_distinguish_contribution_and_exclusion(self):
        # Each split has five equally sized buckets. Only live succeeds in B5.
        # In the first four only peer succeeds, and only on half the starts.
        band = dict(widths=[1]*5, overall=dict(live=36, peer=72, denominator=180),
                    buckets=[dict(only=dict(live=36, peer=0, denominator=36),
                                  without=dict(live=0, peer=72, denominator=144))])
        summary = dict(split_denominator=100, rows=[[20, 40, 20, 0] for _ in range(36)])
        actual = audit.band_margins(band, summary)
        self.assertEqual(actual, [dict(live=Fraction(1, 5), peer=Fraction(2, 5), gap=Fraction(-1, 5),
                                       fifth_contribution=Fraction(1, 5), without_fifth=Fraction(-1, 2))]*36)
        for col in range(4):
            changed = deepcopy(summary)
            changed["rows"][0][col] -= 1
            with self.assertRaises(ValueError):
                audit.band_margins(band, changed)
        with self.assertRaises(ValueError):
            audit.band_margins(band, {**summary, "rows":summary["rows"][:-1]})

    def test_change_interval_ranks_and_differences_above_one(self):
        draws = [bytes([i])*36 for i in range(3)]
        items = [draws[0]]*1600 + [draws[1]]*60800 + [draws[2]]*1600
        changes = [Fraction(-5, 4), Fraction(0), Fraction(8, 7)]+[Fraction(0)]*33
        self.assertEqual(audit.sampled_bounds(changes, items, lambda:None), [changes[0], changes[2]])
        items[0] = items[-1] = draws[1]
        self.assertEqual(audit.sampled_bounds(changes, reversed(items), lambda:None), [0, 0])


class Embedded(unittest.TestCase):
    def setUp(self):
        self.data = dict(primary=dict(denominator=100, live=33, peer=56, delta=-23, signs=[3,7,26],
                                      bootstrap=dict(interval=[-35,-11]), decision="unresolved"))
        self.shell = render.source("shell.html")
        self.raw = canonical(self.data)+b"\n"
        self.resources = b'{"numbers":[]}\n'
        self.css = "html {font-size:100%}\n"
        self.js = "const example = 2 < 3;\n"
        self.page = render.embedded(self.shell,self.css,self.js,self.raw,self.resources,
                                    render.static_summary(self.data))
        self.index = dict(resources=audit.digest(self.resources), source=fingerprint([self.shell,self.css,self.js]))

    def test_two_independent_extractions(self):
        reader = audit.Page(self.page)
        self.assertEqual(reader.extract(self.raw, self.data, self.index), {"numbers":[]})
        self.assertEqual(reader.source_hash(), self.index["source"])
        wrong = deepcopy(self.data)
        wrong["primary"]["delta"] = 23
        with self.assertRaisesRegex(ValueError, "missing value"):
            reader.extract(self.raw, wrong, self.index)

    def test_tampering(self):
        for old,new in ((b'lang="zh-CN"', b'lang="de"'), (b'const example',b'var example'),
                        (b"100%",b"99%"), (b'<main ',b'<main onclick="go()" '),
                        (b'#top',b'https://invalid.example/'), (b"33.000000000%",b"34.000000000%"),
                        (b"connect-src 'none'",b"connect-src data:"), (b'{"numbers":[]}',b'{"numbers":[2]}'),
                        (b'"peer":56',b'"peer":57'),(b'<article>',b'<article><iframe>')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.assertIn(old, self.page)
                audit.Page(self.page.replace(old,new)).extract(self.raw,self.data,self.index)

    def test_canonical_json_and_large_integers(self):
        obj = {"A": [2**53-1, 2**53, -2**53], "B":{"n":10**25-5, "s":"100000000000000000000"}}
        self.assertEqual(audit.decode(canonical(obj)+b"\n"), obj)
        self.assertEqual(audit.big_integers(obj),
                         {("A",1):str(2**53), ("A",2):str(-2**53), ("B","n"):str(10**25-5)})
        for raw in (b"{}", b"[]\n", b'{"a":1,"a":2}\n',b'{"a": 2}\n', b'{"a":NaN}\n'):
            with self.assertRaises(ValueError):
                audit.decode(raw)


if __name__ == "__main__":
    unittest.main()
