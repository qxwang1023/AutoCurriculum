"""Checks for common failure prefixes and the zero-order overlap case."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

from autocurriculum.altitude.shared import PREFIX, Shared, describe, witness


def fatal(actions, masks=None, *, tick=None):
    seq = bytes(map(int, actions))
    masks = bytes([3]*len(seq)) if masks is None else bytes(map(int, masks))
    trip = SimpleNamespace(actions=seq, masks=masks)
    end = len(seq) if tick is None else tick
    loss = SimpleNamespace(tick=end, state=(20, -3, 9), after=(16, -4, 9), viable=2, thrust=seq[end-1])
    return trip, loss


def traces(*items):
    # Stub flights isolate the prefix accounting from dynamics and policy tests.
    result = []
    for side in (0, 1):
        slots = [x[side] for x in items]+[None]*(6-len(items))
        mark = sum(1 << i for i, slot in enumerate(slots) if slot is None)
        result.append((mark, tuple(x[0] if x else None for x in slots), tuple(x[1] if x else None for x in slots)))
    return tuple(zip(*result, strict=True))


def totals():
    neither = dict(n=5, weight=31, both_zero=1, both_zero_weight=16)
    acc = dict(positions=8, denominator=100, paired=dict(neither=neither))
    values = dict(forced_empty=2, forced_empty_weight=24, forced_by_support=0, forced_by_support_weight=0)
    coverage = dict(arms={k:dict(total=values.copy()) for k in ("live", "peer")})
    timing = dict(joint=[[0, 0, 2, 40], [0, 1, 1, 29], [1, 2, 1, 1], [2, 2, 4, 30]],
                  neither=dict(disjoint_failures=dict(positions=1, weight=1)))
    return acc, coverage, timing


class Common(unittest.TestCase):
    def test_five_cases_and_exact_position_weights(self):
        sample = Shared()
        legs = [
            traces((fatal("0"), None), (None, fatal("00"))),
            traces((fatal("00"), fatal("20"))),
            traces((fatal("00"), fatal("02"))),
            traces((fatal("001", tick=2), fatal("002", tick=2))),
            traces(*[(fatal("00","00"), fatal("00","00"))]*6),
        ]
        for i, args in enumerate(legs):
            self.assertEqual(describe(*args)[1], PREFIX[i])
            sample.add(*args, 1 << i)
        sample.add(*traces(), 29)
        sample.add(*traces((None, fatal("0"))), 40)
        result = sample.finish(*totals())
        by = result["by"]
        self.assertEqual(result["neither"], [5,31,1,16])
        self.assertEqual(by["same_tick"]["2"], [2,24,1,16])
        self.assertEqual(by["empty_tick"]["0"], [4,15,0,0])
        self.assertEqual(by["prefix"]["disjoint"], [1,1,0,0])
        self.assertEqual(by["overlap"]["1"], [3,14,0,0])
        for entry in by.values():
            self.assertEqual(list(map(sum, zip(*entry.values(), strict=True))), [5,31,1,16])

        for mode in ("neither", "zero", "coverage", "joint", "disjoint"):
            acc, support, timing = totals()
            if mode=="neither":
                acc["paired"]["neither"]["weight"] += 1
            if mode=="zero":
                acc["paired"]["neither"]["both_zero"] = 0
            if mode=="coverage":
                support["arms"]["peer"]["total"]["forced_empty_weight"] = 15
            if mode=="joint":
                timing["joint"][2][1] = 1
            if mode=="disjoint":
                timing["neither"]["disjoint_failures"]["positions"] = 2
            with self.assertRaises(ValueError):
                sample.finish(acc, support, timing)

    def test_earliest_actual_and_shared_ticks_are_distinct(self):
        args = traces((fatal("0"),None), (fatal("00"),fatal("00")), (fatal("200","000"),fatal("200","000")))
        self.assertEqual(describe(*args), (2, "empty_prefix", (1,2,1,2,3)))
        flipped = tuple(tuple(reversed(pair)) for pair in args)
        self.assertEqual(describe(*flipped), (2, "empty_prefix", (2,1,1,2,3)))
        rotated = traces((fatal("200","000"),fatal("200","000")), (fatal("0"),None), (fatal("00"),fatal("00")))
        self.assertEqual(describe(*args), describe(*rotated))

    def test_orders_that_split_at_the_earlier_of_two_losses(self):
        self.assertEqual(describe(*traces((fatal("001"), fatal("02")))),
                         (1, "boundary_split", (3,2,2,0,0)))
        self.assertEqual(describe(*traces((fatal("001"), fatal("22"))))[1], "early_split")
        self.assertEqual(describe(*traces((fatal("0"), fatal("1"))))[1], "boundary_split")

    def test_empty_rows_and_state_agreement_are_mandatory(self):
        a, x = fatal("00", "00")
        b, y = fatal("00", "03")
        self.assertEqual(witness(a,b,x,y), "same_action")
        for key in ("state","after","viable","thrust"):
            other = deepcopy(y)
            setattr(other, key, None)
            with self.assertRaises(ValueError):
                witness(a,b,x,other)
        with self.assertRaises(ValueError):
            describe(*traces((fatal("00","00"), fatal("01","00"))))
        with self.assertRaises(ValueError):
            describe(*traces((fatal("00"), fatal("001"))))
        with self.assertRaises(ValueError):
            describe(*traces((None, fatal("01"))))

    def test_no_joint_failures(self):
        acc, coverage, timing = totals()
        acc["paired"]["neither"] = dict(n=0, weight=0, both_zero=0, both_zero_weight=0)
        timing["joint"] = [[0, 0, 8, 100]]
        timing["neither"]["disjoint_failures"] = dict(positions=0, weight=0)
        self.assertEqual(Shared().finish(acc, coverage, timing)["neither"], [0]*4)


if __name__ == "__main__":
    unittest.main()
