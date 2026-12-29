"""Synthetic export controls, including pair order and spreadsheet-safe values."""
from csv import DictReader
from io import StringIO
from types import SimpleNamespace
import unittest

from autocurriculum.replication.enrollment import ARMS, Invalid, NAMES, WIDTHS
from autocurriculum.replication.patterns import EVENTS
from autocurriculum.replication.protocol import FRAMES
from autocurriculum.replication.statistics import DEN, PERSON
from autocurriculum.replication.tables import (
    MEASURES, cell, csv, curves, event_row, paired, students,
)


def example():
    delta = [0]*35+[1]
    return dict(a=DEN, b=DEN-1, denominator=DEN, delta=1, signs=[1, 35, 0], split=delta)


def read(rows):
    raw = csv(rows, lambda: None)
    return list(DictReader(StringIO(raw.decode("utf8"))))


class ExportTests(unittest.TestCase):
    def test_costly_or_ambiguous_fields_rejected(self):
        self.assertEqual(cell(None), "")
        self.assertEqual(cell(-3), -3)
        self.assertEqual(cell("012"), "012")
        for bad in (float("nan"), float("inf"), "=1+2", "-2", " @name", "+3", "\trow", {}, []):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                cell(bad)
        for rows in ([["a", "a"], [0, 1]], [["a", "b"], [0]], [["a"]]):
            with self.assertRaises(Invalid):
                csv(rows, lambda: None)
        with self.assertRaises(Invalid):
            paired(dict(example(), delta=0))

    def test_pair_order_and_missing_threshold(self):
        members = []
        for i in range(720):
            record = {k: 0 for k in MEASURES}
            arms = {m: dict(record, first_three=3 if m == "live" else None) for m in ARMS}
            members.append(dict(split=NAMES[i//20], member=1+i%20, dyad=1+(i%20)//2, seed=i+9000, **arms))
        bundle = SimpleNamespace(members=members, summary=dict(clock=None))
        data = read(students(bundle))
        self.assertEqual(len(data), 720)
        self.assertNotIn("clock_final", data[0])
        self.assertEqual(int(data[0]["denominator"]), PERSON)
        self.assertEqual(data[-1]["peer_first_three_steps"], "unattained")
        self.assertEqual(data[-1]["live_first_three_steps"], "6000")
        for i, row in enumerate(data):
            self.assertEqual(row["partner"], data[i^1]["seed"])
            self.assertEqual(row["dyad"], data[i^1]["dyad"])
        members[30]["dyad"] = 1
        with self.assertRaises(Invalid):
            read(students(bundle))

    def test_historical_and_exploratory_series_stay_separate(self):
        frames = [dict(steps=t, J=example(), S=example()) for t in FRAMES]
        scope = dict(curves=frames, areas=dict(J=example(), S=example()))
        summary = dict(historical=scope, analysis=scope, clock=None)
        data = read(curves(SimpleNamespace(summary=summary)))
        # Each population contributes two curves of 21 samples and two integrated areas.
        self.assertEqual(len(data), 88)
        for panel, start in (("SH", 0), ("NH", 44)):
            subset = data[start:start+44]
            self.assertTrue(all(row["panel"] == panel for row in subset))
            self.assertEqual([row["measure"] for row in subset], ["J", "S"]*21 + ["area_J", "area_S"])
            self.assertEqual([int(row["steps"]) for row in subset[:42:2]], list(range(0, 40001, 2000)))
            self.assertEqual([row["steps"] for row in subset[-2:]], ["", ""])
        self.assertEqual(data[44]["delta_36"], "1")
        self.assertEqual(int(data[44]["denominator"]), DEN)
        summary["clock"] = dict(analysis=scope)
        data = read(curves(SimpleNamespace(summary=summary)))
        self.assertEqual(len(data), 132)
        self.assertTrue(all(row["other"] == "clock" for row in data[88:]))
        frames[1]["steps"] = 0
        with self.assertRaises(Invalid):
            read(curves(SimpleNamespace(summary=summary)))

    def test_raw_event_totals_and_weights(self):
        item = dict(by_bucket=[720*x for x in WIDTHS], total=255600, units=DEN)
        for label in EVENTS:
            fields = event_row("NH", "live", label, item)
            self.assertEqual(fields[3:7], [255600, 255600, DEN, DEN])
        with self.assertRaises(Invalid):
            event_row("NH", "live", "lost", dict(item, units=DEN-1))
