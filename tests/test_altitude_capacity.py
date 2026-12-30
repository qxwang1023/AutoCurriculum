"""The raw budget includes all complete files and two partial-write allowances."""

import unittest

from autocurriculum.adapt.resources import RAW_LIMIT
from autocurriculum.altitude.capacity import (COLUMNS, COMPLETE, HIGH, LENGTH, LIMIT, PRIOR,
                                              SEQUENCE, TEMP, WIDTHS, allocation, preflight)
from autocurriculum.runtime import LIMIT_BYTES, Pause


class Capacity(unittest.TestCase):
    def test_full_layout(self):
        detail = allocation(WIDTHS)
        self.assertEqual(detail["per_split_per_arm"], [1160, 2400, 1920, 1440, 960])
        self.assertEqual(720, detail["count_bytes"])
        self.assertEqual(18, len(SEQUENCE))
        self.assertEqual(6, len(PRIOR))
        self.assertEqual(9, len(HIGH))
        self.assertEqual(1596, COMPLETE)
        self.assertEqual(1884, LIMIT)
        self.assertTrue(all(v <= TEMP == 144 for v in LENGTH.values()))
        self.assertEqual(LIMIT, COMPLETE + 2 * TEMP)

    def test_every_value_in_each_lane_is_lossless(self):
        maxima = allocation(WIDTHS)["per_split_per_arm"] * 2
        for i, top in enumerate(maxima):
            row = list(maxima)
            for n in range(top + 1):
                row[i] = n
                raw = COLUMNS.pack(*row)
                self.assertEqual(raw[2*i:2*i+2], n.to_bytes(2, "big"))
                self.assertEqual(tuple(row), COLUMNS.unpack(raw))

    def test_new_work_includes_interruption_and_retry(self):
        for n in range(LIMIT + 1):
            forecast = preflight(64_997_993+n, 227_932_966+n, n)
            self.assertEqual(forecast["four_free"], 123)
            self.assertEqual(forecast["since013_free"], 7_994_750)

    def test_one_byte_below_the_limit_only(self):
        self.assertEqual(1, preflight(RAW_LIMIT - LIMIT - 1, LIMIT_BYTES - LIMIT - 1, 0)["four_free"])
        with self.assertRaises(Pause):
            preflight(RAW_LIMIT - LIMIT, 227_932_966, 0)
        with self.assertRaises(Pause):
            preflight(64_997_993, LIMIT_BYTES - LIMIT, 0)
        with self.assertRaises(Pause):
            preflight(64_999_999, 227_934_977, LIMIT + 1)

    def test_phantom_credit_and_nonpositive_widths(self):
        for values in ((-1, 0, 0), (0, 1, 1), (20, 5, 1), (True, 1, 1)):
            with self.assertRaises(ValueError):
                preflight(*values)
        for sizes in ((), (1, 2, 3, 4), [0] * 5, [1] * 5, [1.2] * 5, [True] * 5, [3277] * 5):
            with self.assertRaises(ValueError):
                allocation(sizes)


if __name__ == "__main__":
    unittest.main()
