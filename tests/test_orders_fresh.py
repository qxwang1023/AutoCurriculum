"""Small deterministic tables and strict capacity checks for supplemental expectations."""
import unittest
from hashlib import sha256
from itertools import product
from pathlib import Path

from autocurriculum.codec import canonical
from autocurriculum.orders.evidence import packed
from autocurriculum.orders.fresh import (DEN, LABELS, LIMIT, MEMBERS, POSITIONS, SPACE, UNITS,
                                         note, pack, profile, unpack)
from autocurriculum.orders.paired import SIZES
from autocurriculum.orders.uniform import Value


class Row:
    def __init__(self, decisions=None):
        self.mapping = decisions or {}

    def mask(self, state):
        return self.mapping.get(state, 0)


class FreshCurve(unittest.TestCase):
    def test_original_branch_and_mass(self):
        groups = ([(1,0,2)], [(2,-1,2)], [(1,0,0)], [(2,-3,1)], [(1,0,1)])
        for m, k in product(range(8), range(8)):
            policy = Row({(1,0,2):m, (2,-1,2):k})
            evaluate = profile(policy, lambda: None)
            (score, gain, loss), hits, tape = evaluate(groups)
            self.assertEqual(len(tape), 45)
            baseline = Value(policy, lambda: None)
            distribution = [baseline(s[0]) for s in groups]
            self.assertEqual(distribution, [int.from_bytes(tape[i:i+8], "big") for i in range(0,45,9)])
            self.assertEqual(hits[2:], ("1","0","1"))
            self.assertEqual(hits, tuple(map(str, tape[8::9])))
            self.assertEqual(gain, sum(h=="0" and p>0 for h,p in zip(hits,distribution)))
            self.assertEqual(loss, sum(h=="1" and p<DEN for h,p in zip(hits,distribution)))
            self.assertGreater(score, 0)
            self.assertEqual(evaluate(groups), ((score, gain, loss), hits, tape))

    def test_committed_width(self):
        self.assertEqual(len(LABELS), 23)
        self.assertEqual(POSITIONS, 20*sum(SIZES))
        self.assertEqual(SPACE, 47400)
        identity = sha256(b"local").digest()
        rows = {k:[(UNITS, 0, POSITIONS)]*23 for k in MEMBERS}
        rows["peer"][0] = (0, POSITIONS, 0)
        value = pack(rows, identity)
        self.assertEqual(unpack(value), (rows, identity))
        self.assertEqual(len(canonical(value)), 962)
        self.assertLessEqual(len(packed("a"*64, "SH36", value, 159.999999)), LIMIT)
        for q in (value[:-1], value+"x", " "*960, "0"):
            with self.assertRaises(ValueError):
                unpack(q)
        note(Path(__file__).resolve().parents[1])

    def test_reject_counts_or_unsupported_units(self):
        for entry in [(UNITS+1,0,0), (1,-1,0), (1,POSITIONS,1), (1,1,True)]:
            with self.assertRaises(ValueError):
                pack({k:[entry]*23 for k in MEMBERS}, bytes(32))
        with self.assertRaises(ValueError):
            pack({k:[(1,0,1)]*22 for k in MEMBERS}, bytes(32))


if __name__=="__main__":
    unittest.main()
