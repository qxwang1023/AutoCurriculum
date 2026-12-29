"""Independent direct interpreters. Only hand-built policies in these tests."""
from base64 import b64encode
from random import Random
import unittest
import zlib

from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.retention.flight import Frame
from autocurriculum.world import step
from tools import replication_paths as independent
from tools.replication_verify import check_rows, check_tree, hits, legal_dispatch
from tools.replication_geometry import buckets, budget_sets


def stream(data, suffix=b""):
    return b64encode(zlib.compress(data)+suffix).decode("ascii")


START = (1, 0, 2)
KEY = bytes([255, 255, 255, 5])


def mapping(h, v, f):
    if f < 4:
        return f
    return 5 if (f+2)**2 - 4*h - 2*v*v >= 1 else 4


class PathTests(unittest.TestCase):
    def test_stored_changes(self):
        text = stream(KEY + bytes([8+5, 8*19+1, 0]))
        raw = independent.decode(text)
        full = checked_frames(text, lambda: None)
        self.assertEqual(raw, {770: bytes([0]+[5]*19+[1])})
        for tick in range(21):
            check_rows(full[tick], raw, tick)
        with self.assertRaises(ValueError):
            check_rows(full[19], raw, 20)
        self.assertEqual(independent.lookup(raw, START, 19), 5)
        self.assertEqual(independent.lookup(raw, START, 20), 1)
        self.assertEqual(independent.lookup(raw, (1, 0, 1), 20), 0)
        for state in ((1, 0, 25), (1, 32, 2), (1, 1.0, 2), (1, 1, -1), (0, -1, 1)):
            with self.subTest(state=state), self.assertRaises(ValueError):
                independent.lookup(raw, state, 0)

    def test_reject_invalid_stream(self):
        for data in (b"", b"\xff", b"\0", KEY, KEY+b"\0", KEY+b"\x08\0", KEY+b"\x01\0",
                     KEY+bytes([9, 9, 0]), KEY+bytes([9, 162, 0]), KEY+bytes([9, 0, 0, 10, 0]),
                     bytes([255, 255, 2, 10, 0]), bytes([255, 255, 8, 9, 0]),
                     KEY + bytes([9, 0, 1, 9])):
            with self.subTest(data=data), self.assertRaises(ValueError):
                independent.decode(stream(data))
        with self.assertRaises(ValueError):
            independent.decode(stream(KEY+bytes([9, 0]), b"extraneous"))

    def test_impact_and_ties(self):
        table = independent.decode(stream(KEY + bytes([13, 0])))
        line = independent.trajectory(table, START, 20, 15)
        trail, label = independent.details(line, START)
        self.assertEqual(label, "crash")
        self.assertEqual(trail[0], (START, 5, 2, (2, 1, 0)))
        self.assertEqual(trail[-1][-1], (0, -2, 0))
        self.assertEqual(list(line), [22, 0, 0, 0, 129])
        with self.assertRaisesRegex(ValueError, "terminal"):
            independent.details(line[:-1]+bytes([128]), START)
        with self.assertRaisesRegex(ValueError, "decision"):
            independent.details(bytes([21])+line[1:], START)
        words, _, labels = independent.direct(table, 20, [START])
        self.assertEqual(labels, {"mixed": 1})
        self.assertEqual([words[0] >> i & 1 for i in independent.JOINT], [1, 1, 1, 0, 0, 0])
        self.assertEqual(hits(words*355), [0]*5)
        self.assertEqual(hits([0xf801]*355), [107, 89, 71, 53, 35])

    def test_all_orders_identical_even_on_failure(self):
        trace = {768: bytes([1])*21, 760: bytes([1])*21}
        starts = [(1, 0, 0), (1, -1, 0), (1, 1, 0), (1, -2, 0)]
        words, _, labels = independent.direct(trace, 20, starts)
        self.assertEqual(words, [65535, 0, 65535, 0])
        self.assertEqual(labels, {"unique_land": 1, "unique_miss": 1,
                                  "forced_land": 1, "forced_miss": 1})

    def test_physics_against_reference(self):
        terminals = set()
        for h in (1, 2, 24, 39, 40):
            for v in range(-6, 7):
                for f in (0, 1, 2, 3, 4, 24):
                    for a in range(min(f, 2)+1):
                        for left in (1, 2, 24):
                            state = h, v, f
                            target = step(state, a, left)
                            after, kind = independent.advance(state, a, left)
                            terminals.add(kind)
                            self.assertEqual(after, target.state)
                            self.assertEqual("" if kind is None else independent.LABELS[kind],
                                             target.outcome)
        self.assertEqual(terminals, {None, 0, 1, 2, 3})
        for a in (-1, True, 2, 3):
            with self.assertRaises(ValueError):
                independent.advance((2, 0, 1), a, 2)

    def test_all_physical_starts_and_partial_frame(self):
        stream = Random(42)
        groups = buckets(budget_sets(lambda: None))
        starts = [s for row in groups for s in row]
        frame = {}
        table = {}
        for h, v, f in starts:
            g = mapping(h, v, f)
            m = stream.randrange(2 << min(f, 2))
            if m:
                frame[h, v, g] = m
                table[512*h+8*(v+32)+g] = bytes([0]+[m]*20)
        check_rows(frame, table, 1)
        engine = Frame(Policy(mapping, frame))
        fast = engine.evaluate(starts)
        slow, _, kinds = independent.direct(table, 1, starts)
        self.assertEqual(slow, list(fast))
        self.assertEqual(sum(kinds.values()), len(starts))
        dispatch = legal_dispatch()
        n, edges = check_tree(starts, engine, table, 1, dispatch)
        self.assertGreater(edges, n)
        key = starts[0], 24
        seen, success = engine.memo[key]
        engine.memo[key] = (seen, success ^ 1)
        with self.assertRaisesRegex(ValueError, "suffix"):
            check_tree(starts, engine, table, 1, dispatch)
        engine.memo[key] = (seen ^ 1, success)
        with self.assertRaisesRegex(ValueError, "lanes"):
            check_tree(starts, engine, table, 1, dispatch)


if __name__ == "__main__":
    unittest.main()
