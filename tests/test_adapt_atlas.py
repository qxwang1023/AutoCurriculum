from unittest import TestCase

from autocurriculum.adapt.atlas import encode_trace, flight_rows, pack, restore
from autocurriculum.precision.policies import Frozen, pack as policy_pack


class AtlasChecks(TestCase):
    def setUp(self):
        self.frozen = Frozen(lambda h, v, f: f, {(2, 0, 2): 1, (1, -1, 2): 2})

    def test_alternative_decisions_are_preserved(self):
        # Only annotate suffix masks if they are not all singleton maxima.
        self.assertEqual(encode_trace([2, 0, 2], "01", "1", self.frozen), ("1101", True))
        self.frozen.frame[1, -1, 2] = 6
        self.assertEqual(encode_trace([2, 0, 2], "01", "1", self.frozen), ("1101/6", False))
        self.frozen.frame.clear()
        self.assertEqual(encode_trace([3, 0, 2], "00", "0", self.frozen), ("0000/0", False))
        self.assertEqual(encode_trace([1, 0, 2], "0", "1", self.frozen), ("010", False))

    def test_wrong_actions_and_unaffordable_masks_are_rejected(self):
        with self.assertRaises(ValueError):
            encode_trace([2, 0, 2], "02", "0", self.frozen)
        self.frozen.frame[3, 0, 0] = 3
        with self.assertRaises(ValueError):
            encode_trace([3, 0, 0], "0", "0", self.frozen)
        with self.assertRaises(ValueError):
            encode_trace([3, 0, 0], "", "0", self.frozen)

    def test_successful_coast_without_training_remains_unvisited(self):
        fuel = dict(kind="energy", bias=1, height=4, low=4, minimum=4, offset=2, speed=2)
        sizes = [107, 89, 71, 53, 35]
        pool = [[[1, 0, 0]]*n for n in sizes]
        frames = [dict(step=k*2000, q=[]) for k in range(21)]
        result = dict(curve=[dict(step=k*2000, bits=["1"*n for n in sizes]) for k in range(21)],
                      b5=[["0"]*35 for k in range(21)])
        tokens, masks, strict, counts = flight_rows(dict(policy=policy_pack(frames)), {"fuel": fuel}, pool, result)
        self.assertEqual((len(tokens), len(masks[-1]), strict), (21, 35, 0))
        self.assertEqual(tokens[-1].split(), ["010"]*35)
        self.assertEqual(counts["unvisited_success"], 355)
        self.assertEqual((counts["b5_unique_success"], counts["b5_success"]), (0, 35))

    def test_compression_is_lossless_and_rejects_corruption(self):
        packet = pack([["0000/0 1101/6"]])
        self.assertEqual(restore(packet), [["0000/0 1101/6"]])
        with self.assertRaises(ValueError):
            restore(dict(packet, sha="0"*64))
