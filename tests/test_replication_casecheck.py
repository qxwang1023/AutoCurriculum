"""Cross-check visible case records using tiny synthetic policy streams."""
from base64 import b64encode
from copy import deepcopy
from struct import pack
from types import SimpleNamespace
import unittest
from zlib import compress

from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.replication import cases
from autocurriculum.retention.flight import Frame
from tools import replication_casecheck as check
from tools.replication_finite import frontier, predecessors


FUEL = dict(kind="energy", height=4, speed=2, offset=2, bias=1, low=4, minimum=4)
ARMS = ("live", "peer")


def policy(key, changes):
    return b64encode(compress(key+bytes([*changes, 0]))).decode("ascii")


def fixture(start, policies, strict=None):
    """Only position 0 is queried. Pad its row to the published 355-word format."""
    study = SimpleNamespace(panel={"NH01": {"seeds": [101, 102]}},
                            original={"arms": {a: {"fuel": FUEL} for a in ARMS}},
                            timer=SimpleNamespace(check=lambda: None))
    rows, grid, streams = {}, [], []
    for arm, code in zip(ARMS, policies, strict=True):
        rows[arm] = [dict(method=arm, seed=101, policy=code)]
        cells = [Frame(Policy(lambda h, v, f: f, r)).evaluate((start,))
                 for r in checked_frames(code, study.timer.check)]
        grid.append(cells)
        streams.append(b"".join(pack(">H", cell[0]) + bytes(708) for cell in cells))
    training = SimpleNamespace(name="NH01", rows=rows)
    outcomes = SimpleNamespace(name="NH01", grid=[grid], digest=bytes(range(32)))
    address = dict(split="NH01", member=1, seed=101, start=list(start), bucket=1, index=0)
    expected = cases.explain(study, training, outcomes, ((start,),), address)
    if strict:
        expected["strict_arm"] = strict
    result = check.detail(address, 102, (start,), policies, streams, outcomes.digest.hex(), strict)
    check.compare(result, expected)
    return result, streams


class CaseCheckTests(unittest.TestCase):
    def test_mixed_tie_and_recovery(self):
        key = bytes([255, 255, 255, 5])  # (1, 0, 2)
        mixed = policy(key, [9, 13, 9, 8*17+5])
        steady = policy(key, [9])
        case, _ = fixture((1, 0, 2), [mixed, steady])
        live, peer = [case["arms"][a] for a in ARMS]
        self.assertEqual(live["success_count"], [4, 6, 3]+[6]*17+[3])
        self.assertEqual(live["losses"], [2, 20])
        self.assertEqual(live["recoveries"], [3])
        self.assertIsNone(live["durable"])
        self.assertEqual(peer["durable"], 1)
        self.assertEqual(case["order"], "120")
        self.assertIsNone(case["first_between"]["102"])
        self.assertEqual(case["first_between"]["120"], 1)
        self.assertEqual(live["paths"]["120"]["fatal"], 1)
        self.assertEqual(live["paths"]["120"]["moves"][0]["end"], "")
        self.assertEqual(live["paths"]["120"]["terminal"], "crash")
        self.assertFalse(live["paths"]["120"]["strict"])
        with self.assertRaisesRegex(ValueError, "unique failure"):
            fixture((1, 0, 2), [mixed, steady], "live")

    def test_strict_failure_and_single_bit(self):
        key = bytes([255, 255, 252])  # (1, -1, 2)
        start = (1, -1, 2)
        codes = [policy(key, [9]), policy(key, [10])]
        case, streams = fixture(start, codes, "live")
        live = case["arms"]["live"]
        self.assertIsNone(live["first"])
        self.assertEqual(case["order"], "012")
        self.assertTrue(all(p == live["paths"]["012"] for p in live["paths"].values()))
        self.assertEqual(live["paths"]["012"]["moves"], [
            dict(tick=1, state=[1, -1, 2], mask=1, action=0, after=[0, -2, 2],
                 end="crash", safe=[1, 2])])
        damaged = bytearray(streams[0])
        damaged[1] ^= 1
        with self.assertRaisesRegex(ValueError, "individual order"):
            check.course(codes[0], damaged, 0, start)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            check.course(codes[1], streams[1][:-1], 0, start)
        wrong = deepcopy(case)
        wrong["arms"]["peer"]["paths"]["012"]["moves"][0]["action"] = True
        with self.assertRaisesRegex(ValueError, "case payload"):
            check.compare(case, wrong)
        with self.assertRaisesRegex(ValueError, "case payload"):
            check.compare({}, {})

    def test_last_tick_and_escape(self):
        self.assertEqual(check.viable((1, -1, 2), 1), [1])
        self.assertEqual(check.viable((1, -1, 2), 2), [1, 2])
        self.assertEqual(check.viable((40, 1, 2), 1), [])
        self.assertEqual(check.viable((1, 0, 0), 1), [0])
        self.assertEqual(check.viable((2, 0, 0), 24), [])

    def test_backward_boundary(self):
        ground = (1, -1, 2)
        coast = (1, 0, 0)
        braking = (1, -2, 2)
        dry = (1, -1, 0)
        reached = {ground, coast, braking, dry}
        self.assertEqual(predecessors(reached, ()), {ground: 2, coast: 1, braking: 4})
        allowed = predecessors(reached, {coast: 1})
        self.assertEqual(allowed, {ground: 6, coast: 1, braking: 4})
        self.assertEqual(predecessors({(2, 0, 2)}, {(1, -1, 2): 2}), {(2, 0, 2): 1})
        with self.assertRaisesRegex(ValueError, "layers"):
            frontier("[]", lambda: None)


if __name__ == "__main__":
    unittest.main()
