"""Cross-check the independent reader on synthetic words and known arithmetic."""
from fractions import Fraction
from itertools import product
from random import Random
from unittest import TestCase

from autocurriculum.retention.flight import FULL
from autocurriculum.retention.timeline import timeline
from tools.retention_endpoint import BITSETS, DEN, WIDTHS, final_counts, units
from tools.retention_verify import add_ordinary, add_pressure, passed, reconstruct


class ReferenceTests(TestCase):
    def test_all_lanes_and_scopes(self):
        self.assertEqual(BITSETS, (FULL["both"], FULL["empty"], FULL["tie"]))
        for m in range(65536):
            for lane, name in zip((1, 6, 11), ("empty", "tie", "both"), strict=True):
                self.assertEqual(passed(m, lane), int((m & FULL[name]) == FULL[name]))

    def test_direct_transitions_on_short_histories(self):
        for pattern in product((0, 65535), repeat=9):
            words = (*pattern, *([pattern[-1]]*12))
            hits, kept, events = reconstruct(words)
            first = timeline(bool(x) for x in words)
            self.assertEqual((tuple(hits), tuple(kept), tuple(events)),
                             (first.hits, first.retained, first.events))

    def test_full_student_weights(self):
        self.assertEqual(units([20*n for n in WIDTHS]), DEN//36)
        rng = Random(343)
        for _ in range(60):
            data = [rng.randrange(-20*w, 20*w+1) for w in WIDTHS]
            expected = sum(Fraction(n, 100*w) for n, w in zip(data, WIDTHS, strict=True))
            self.assertEqual(expected, Fraction(units(data)*36, DEN))

    def test_old_failure_word_and_new_success_word(self):
        blank = dict(checks={"flights":7100}, misses=[])
        old = {"live":dict(blank, misses=[[0, 1<<15]]),
               "peer":dict(blank, misses=[[0, 1<<7], [354, 1]]), "clock":blank}
        final, separate = final_counts(old)
        self.assertEqual(final[0], [2139,2140,2140,2139,2139])
        self.assertEqual(final[-1], [700,699,700,699,700])
        self.assertEqual(separate[0], [2140,2140,2140,2139])
        self.assertEqual(separate[-1], [700,700,699,699])

    def test_direct_body_order(self):
        counts = [0]*1150
        ok, partial = [65535]*21, [1]*21
        add_ordinary(counts, [[ok], [partial], [ok]], [(0,0,[1,0,1])])
        self.assertEqual(counts[:10], [1,0,1,1,0,1,0,0,1,1])
        self.assertEqual(counts[1050:1054], [1,0,0,0])
        self.assertEqual(counts[1110:1112], [1,1])
        self.assertEqual(counts[1120:1122], [0,0])
        focus = [0]*252
        add_pressure(focus, [(ok, partial), (ok, ok)])
        self.assertEqual(focus[-12:], [1,0,0,1,1,1]*2)
