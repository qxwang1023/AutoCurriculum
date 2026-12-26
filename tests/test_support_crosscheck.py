"""Perturb raw flags and charge records rather than using the main scoring utilities."""
import unittest

from autocurriculum.support.records import windows
from tools.support_crosscheck import DEN, check_flight, measures, practice


class AuditTests(unittest.TestCase):
    def test_all_flags_and_first_move(self):
        origins = [[1, 0, 2]]*35
        flags = "1"*(355*21)
        stored = [flags, [[4, 3, 0]], [], [["1"]*3+["0"]+["1"]*31], None]
        stats, n = measures(stored, origins)
        self.assertEqual(n, 35)
        self.assertEqual(stats["end"], DEN)
        self.assertEqual(stats["auc"], DEN)
        self.assertEqual(stats["firm"], DEN-DEN//175)
        self.assertEqual(stats["path"], DEN-DEN//35)
        stored[0] = "0"*355+flags[355:]
        self.assertEqual(measures(stored, origins)[0]["auc"], DEN*39//40)
        stored[0] = flags[:-1]+"0"
        with self.assertRaises(ValueError):
            measures(stored, origins)

    def test_motion(self):
        check_flight((1, -2, 2), "4", True)
        check_flight((2, -2, 0), "1", False)
        with self.assertRaises(ValueError):
            check_flight((2, -2, 0), "4", True)
        with self.assertRaises(ValueError):
            check_flight((1, -2, 2), "41", True)
        with self.assertRaises(ValueError):
            check_flight((2, -2, 0), "1", True)
        with self.assertRaises(ValueError):
            check_flight((3, 0, 0), "1", False)

    def test_charge_decoding(self):
        for n in (15, 260):
            raw = windows([[n]*5]*20, [[400]*5]*20)
            vector = practice(["", raw, 0, 0, [], 0, {}])
            self.assertEqual(len(vector), 210)
            self.assertTrue(all(v == .2 for v in vector))


if __name__ == "__main__":
    unittest.main()
