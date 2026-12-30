"""Scope, admission, four-split anchors, clean replay costs and paired report checks."""

from contextlib import nullcontext, redirect_stdout
from fractions import Fraction
from hashlib import sha256
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autocurriculum.altitude.capacity import HIGH
from autocurriculum.altitude.estimation import SPLIT
from autocurriculum.altitude.evidence import observation_block
from autocurriculum.altitude.examples import KINDS
from autocurriculum.altitude.panels import Anchors, LABELS, PanelAudit, Progress, ROSTERS, verify_comparisons


def observations(names):
    return [SimpleNamespace(name=s, digest=sha256(s.encode()).digest(), counts=((j,)*5, (11,)*5))
            for j, s in enumerate(names)]


def inventory():
    records = {}
    for i, (key, names) in enumerate(HIGH.items()):
        values = observations(names)
        records[key] = observation_block(key, values) + bytes([i])*32
    return SimpleNamespace(records=records)


def comparison(name="NH"):
    common = dict(live=42, peer=38, delta=4, denominator=123, signs=[22, 2, 12], no_variation=False)
    old = dict(**common, interval=[-1, 8], student_signs=[23, 677, 20])
    primary = dict(**common, bootstrap=dict(interval=[-1, 8]), rows=[dict(live=2, peer=1) for _ in range(36)])
    inferred = [[Fraction(2, SPLIT), Fraction(1, SPLIT)] for _ in range(36)]
    bands = {k: dict(overall=dict(**common, interval=[-1, 8]), cases=dict.fromkeys(KINDS),
                     students=[23, 677, 20], cohort=name) for k in LABELS}
    return bands, old, primary, inferred


class Verification(unittest.TestCase):
    def test_release_required_before_loading_an_archive_or_student(self):
        mock = SimpleNamespace(timer=SimpleNamespace(batch=nullcontext),
                               program=SimpleNamespace(previous=object()))
        with patch("autocurriculum.altitude.panels.published", side_effect=ValueError("unreleased")), \
                patch("autocurriculum.altitude.panels.restore") as restore, \
                patch("autocurriculum.altitude.panels.Archive") as archive:
            for name in ("NH", "SH"):
                with self.assertRaisesRegex(ValueError, "unreleased"):
                    PanelAudit(mock, name, None)
            restore.assert_not_called()
            archive.assert_not_called()

    def test_anchors_accepted_only_as_complete_ordered_blocks(self):
        review = Anchors(inventory(), "NH")
        with self.assertRaises(ValueError):
            review.finish()
        for names in HIGH.values():
            for item in observations(names):
                review.add(item)
            self.assertEqual(review.pending, [])
        review.finish()
        with self.assertRaises(ValueError):
            review.add(observations(("NH01",))[0])

    def test_tamper_one_count_or_one_trace_and_anchor_fails(self):
        for change in ("digest", "count"):
            review = Anchors(inventory(), "NH")
            block = observations(HIGH["H01.bin"])
            if change == "digest":
                block[0].digest = bytes(32)
            else:
                block[0].counts = ((0, 1, 0, 0, 0), (11,)*5)
            for item in block[:3]:
                review.add(item)
            with self.assertRaises(ValueError):
                review.add(block[-1])

    def test_historical_split_cannot_enter_primary_anchors(self):
        older = observations(ROSTERS["SH"])
        review = Anchors(None, "SH")
        with self.assertRaises(ValueError):
            review.add(observations(ROSTERS["NH"])[0])
        for item in older:
            review.add(item)
        review.finish()
        with self.assertRaises(ValueError):
            Anchors(inventory(), "NH").add(older[0])

    def test_costs_never_pool_student_or_clock_arms(self):
        log = Progress(SimpleNamespace(check=lambda: None), None, "SH")
        row = (.3, .2, .4)
        with redirect_stdout(StringIO()):
            for i in range(1, 11):
                log.cost("SH01", i, [row]*4)
                log.clock("SH01", i, [row]*2)
            log.external(1600000, 190000000, 11.5)
            log.verified("SH01", "b"*64, 90)
            log.finish()
        self.assertEqual(log.count, 1)
        self.assertEqual(log.steps, 2400000)
        self.assertEqual(log.foreign, 1600000)
        self.assertEqual(log.times["clock"][0], 800000)
        with self.assertRaises(ValueError):
            log.verified("SH03", "b"*64, 90)
        with self.assertRaises(ValueError):
            log.clock("SH01", 1, [row])

    def test_secondary_numerators_intervals_and_omission_inversion(self):
        args = comparison()
        self.assertEqual(set(verify_comparisons(*args)), set(KINDS))
        for item in ("primary", "signs", "endpoint", "interval", "student", "contrast"):
            bands, old, main, parts = comparison()
            if item == "primary":
                main["peer"] += 1
            if item == "signs":
                old["signs"] = [22, 3, 11]
            if item == "endpoint":
                bands["original"]["overall"]["denominator"] += 1
            if item == "interval":
                main["bootstrap"]["interval"][0] -= 1
            if item == "student":
                old["student_signs"][0] += 1
            if item == "contrast":
                parts[1][0] += Fraction(1, SPLIT)
            with self.assertRaises(ValueError):
                verify_comparisons(bands, old, main, parts)


if __name__ == "__main__":
    unittest.main()
