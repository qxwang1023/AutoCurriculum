"""Exact decision compression, accounting and supported outcomes."""
from fractions import Fraction
from random import Random
from unittest import TestCase

from autocurriculum.adapt.decoding import row_function
from autocurriculum.codec import ROOT, read_json
from autocurriculum.precision.policies import pack, unpack, verify
from autocurriculum.support import codec
from autocurriculum.support.evaluate import (SIZES, WIDTH, action, classify, measure_policy,
                                             restore, support)
from autocurriculum.support.records import check_support, recover, stress_support, windows
from autocurriculum.support.registry import CHALLENGE


class Coder(TestCase):
    def test_all_legal_maxima_and_random_changes(self):
        r = Random(914)
        original = []
        policies = []
        for _ in range(5):
            frames = []
            rows = {}
            for j in range(21):
                if j:
                    for k in range(45):
                        point = (r.randint(1, 40), r.randint(-32, 31), r.randrange(6))
                        rows[point] = [r.random() for _ in range(3)]
                    for g in range(6):
                        mask = 1+(j-1) % ((1 << min(3, g+1))-1)
                        rows[1, -32, g] = [float(bool(mask & (1 << a))) for a in range(3)]
                frames.append(dict(step=2000*j, q=[[*key, *v] for key, v in sorted(rows.items())]))
            original.append(frames)
            policies.append(pack(frames))
        stream = codec.combine(policies)
        actual = codec.separate(stream, len(policies))
        self.assertEqual(actual, policies)
        for history, encoded in zip(original, actual):
            verify(history, encoded)
            self.assertEqual(len(unpack(encoded)), 21)

    def test_adaptive_weights_rescale_without_losing_events(self):
        source = [j % 3 if j % 20 == 0 else 0 for j in range(42000)]
        writer = codec.Encoder()
        for code in source:
            writer.emit("repeat", 3, code)
        reader = codec.Decoder(writer.finish())
        self.assertEqual([reader.take("repeat", 3) for _ in source], source)
        reader.finish()

    def test_reject_invalid_and_truncated_changes(self):
        for malformed in (b"\xff", b"\x00", b"\xff\xff\x02\x00", b"\xff\xff\x02\x0a\x00",
                          b"\xff\xff\x02\x09\x09\x00", b"\xff\xff\x02\xb1\x00"):
            with self.subTest(raw=malformed), self.assertRaises(ValueError):
                codec.encode_one(codec.Encoder(), malformed)
        for stream in (b"", b"\xff"*8, b"\x00"*4):
            with self.assertRaises(ValueError):
                codec.Decoder(stream)
        with self.assertRaises(ValueError):
            codec.separate(codec.combine(["eNoDAAAAAAE="]), 0)

    def test_reject_trailing_or_exhausted_bytes(self):
        writer = codec.Encoder()
        for n in range(256):
            writer.literal(n)
        data = writer.finish()
        reader = codec.Decoder(data[:-1])
        with self.assertRaises(ValueError):
            for _ in range(256):
                reader.literal()
        reader = codec.Decoder(data+b"\x00")
        self.assertEqual([reader.literal() for _ in range(256)], list(range(256)))
        with self.assertRaises(ValueError):
            reader.finish()


class Evidence(TestCase):
    def test_exact_counts_and_wide_fallback(self):
        for n in (0, 255, 256, 1908):
            a = [[1, 1, n, 0, 0]] * 20
            b = [[0, 1, n, 1, 1998-n]] * 20
            self.assertEqual(recover(windows(a, b)), (a, b))
        for invalid in ([], [[1, 2, 3, 4, 5]]*20, [[0, 0, 0, -1, 2001]]*20):
            with self.assertRaises(ValueError):
                windows([[1]*5]*20, invalid)

    def test_ties_and_absence_take_lowest_legal_action(self):
        self.assertEqual([action(i) for i in range(8)], [0, 0, 1, 0, 2, 0, 1, 0])
        self.assertEqual([classify(i) for i in range(8)],
                         ["unvisited", "strict", "strict", "tie", "strict", "tie", "tie", "tie"])
        with self.assertRaises(ValueError):
            classify(8)

    def test_both_is_joint_within_student_and_first_step_only(self):
        data = ["1"*(21*WIDTH), [], [], [["21", "13"]+["4"]*33], None]
        pool = [[], [], [], [], list(map(list, CHALLENGE))]
        def decode():
            return restore(data, "live", 51, sealed=False, trace_all=False)
        res = support(decode(), pool)
        self.assertEqual(res, dict(firm=1, path=Fraction(34, 35), both=1))
        data[1] = [[4, 1, 0]]
        with self.assertRaises(ValueError):
            decode()
        data[3][0][1] = "03"
        res = support(decode(), pool)
        self.assertEqual(res, dict(firm=Fraction(174, 175), path=Fraction(34, 35), both=0))
        data[1] *= 2
        with self.assertRaises(ValueError):
            decode()

    def test_one_step_exact_landing_and_shadow(self):
        fuel = read_json(ROOT / "configs/practice/089.json")["fuel"]
        frames = [dict(step=i*2000, q=[] if not i else [[1, -1, 1, 0., 1., 0.]]) for i in range(21)]
        starts = [[[1, -1, 1] for _ in range(n)] for n in SIZES]
        data = measure_policy(pack(frames), fuel, starts, lambda: None, trace_all=True)
        r = restore(data, "clock", 56, sealed=False, trace_all=True)
        self.assertEqual(r["curve"][0]["bits"], ["0"*n for n in SIZES])
        self.assertEqual(r["curve"][-1]["bits"], ["1"*n for n in SIZES])
        self.assertEqual(r["flights"][0][0], "0")
        self.assertEqual(r["flights"][-1][0], "2")
        self.assertEqual(support(r, None), dict(firm=1, path=1))

    def test_focus_evidence_includes_intermediate_visits(self):
        fuel = read_json(ROOT / "configs/practice/089.json")["fuel"]
        key = row_function(fuel)(14, -4, 8)
        history = dict(fuel=fuel, snapshots=[dict(q=[[14, -4, key, 0., .4, .3]])],
                       records=[[0, 0, "01", ""]])
        row = stress_support(history, [[[18, -3, 8]]])
        self.assertEqual(row[0][1], [[8, 1, 1]])
        self.assertEqual(check_support(row, fuel), [2, 0])
        row[0][1][0][0] = 0
        with self.assertRaises(ValueError):
            check_support(row, fuel)

    def test_reject_spurious_flags_and_missing_errors(self):
        for text in ("1"*20, "x" + "1"*(21*WIDTH-1), "0"*(21*WIDTH)):
            with self.assertRaises(ValueError):
                restore([text, [], [], [["1"]*35], None],
                        "clock", 4, sealed=False, trace_all=False)
