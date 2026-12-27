"""Small enumerable policy and state spaces for the second implementation."""
from base64 import b64decode, b64encode
from itertools import product
import unittest

from autocurriculum.adapt.decoding import row_function
from autocurriculum.codec import ROOT, read_json
from autocurriculum.orders.baseline import masks_identity
from autocurriculum.orders.flight import TABLES
from autocurriculum.pools import minimum_fuel
from autocurriculum.precision.policies import STEPS, pack, unpack
from autocurriculum.support.codec import combine
from tools.orders_reference import Symbols, actions, frame_proof, map_function, play, possible
from tools.orders_verify import point


def toy():
    sequence = []
    for i, t in enumerate(STEPS):
        rows = []
        if t:
            rows.append([1, -32, 0, 1, 5, 8])
            rows.append([1, -32, 1, 1, 1, 8])
            rows.append([14, -4, 4, (i % 3) * .5, .5, (i % 4)*.5])
        if i >= 10:
            rows.append([40, 31, 5, -1, 0, 0])
        sequence.append(dict(step=t, q=rows))
    return pack(sequence)


class Reference(unittest.TestCase):
    def test_alternate_decode(self):
        original = toy()
        reader = Symbols(combine([original] * 4))
        for _ in range(4):
            rows = reader.student()
            self.assertEqual(frame_proof(rows), masks_identity(unpack(original)))
        reader.done()

    def test_truncated_and_extra_action_data(self):
        encoded = b64decode(combine([toy()]))
        for broken in (b"", b"\0"*5, encoded[:-1], encoded + b"\x00"):
            with self.assertRaises(ValueError):
                stream = Symbols(b64encode(broken))
                stream.student()
                stream.done()

    def test_row_functions_on_full_archivable_domain(self):
        config = read_json(ROOT/"runs/1142/config.json")
        for arm in ("clock", "empirical", "joint"):
            spec = config["arms"][arm]["fuel"]
            expected = row_function(spec)
            reference = map_function(spec)
            for h, v, f in product(range(1, 41), range(-32, 32), range(25)):
                key = reference(h, v, f)
                self.assertEqual((key >> 9, (key >> 3) % 64 - 32, key % 8),
                                 (h, v, expected(h, v, f)))

    def test_full_state_feasibility(self):
        for h, v, f, left in product(range(1, 6), range(-4, 2), range(7), range(1, 6)):
            self.assertEqual(possible(h, v, f, left), minimum_fuel(h, v, left) <= f)
        self.assertTrue(possible(15, -4, 8, 24))
        self.assertFalse(possible(11, -4, 7, 23))

    def test_choice_tables(self):
        for (scope, order), table in TABLES.items():
            original = actions(scope, order)
            for fuel, row in enumerate(table):
                self.assertEqual(original[fuel], [x for x in row if x is not None])

    def test_displacement_and_independent_play(self):
        self.assertEqual(point((15, -4, 8), [0, 2, 2, 2, 2]), (0, -1, 0))
        self.assertEqual(point((15, -4, 8), [1]), (11, -4, 7))
        trace = play((3, 0, 2), {}, lambda *x: 0, 20, actions("both", "210"))
        self.assertEqual(trace[1], bytes([2, 0, 0, 0, 0]))
        self.assertEqual(trace[2], (0, -3, 0))
        self.assertEqual(trace[3], "crash")
