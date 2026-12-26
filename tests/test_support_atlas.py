"""Support attribution uses actual attempts, including a first move with none."""
import unittest

from autocurriculum.support.atlas import support_counts


class LaunchTests(unittest.TestCase):
    def test_empty_and_tied(self):
        empty = support_counts(0, 1, [None, []])
        self.assertEqual((empty["absent"], empty["default_wins"], empty["firm"]), (1, 1, 0))
        tie = support_counts(6, 1, [[-.25, .2, .2], [[8, 1, 3], [10, 2, 4]]])
        self.assertEqual((tie["ties"], tie["action1"], tie["preferred1"], tie["firm"]), (1, 1, 0, 0))
        self.assertEqual(tie["tried"], 3)

    def test_borrowed_success(self):
        events = [[9, 0, 4], [9, 2, 12]]
        counts = support_counts(1, 1, [[.3, 0., -.1], events])
        self.assertEqual((counts["strict"], counts["wins"], counts["firm"]), (1, 1, 1))
        self.assertEqual((counts["tried"], counts["tried_exact"], counts["borrowed_firm"]), (4, 0, 1))
        counts = support_counts(2, 1, [[-.1, 0., -.2], events])
        self.assertEqual((counts["tried"], counts["unsupported_firm"]), (0, 1))

    def test_exact_attempts(self):
        evidence = [[0., .2, .7], [[8, 1, 1], [8, 2, 2], [10, 1, 6], [11, 2, 7]]]
        stats = support_counts(4, 0, evidence)
        self.assertEqual((stats["preferred2"], stats["firm"], stats["visits"]), (1, 0, 16))
        self.assertEqual((stats["exact"], stats["tried"], stats["tried_exact"]), (3, 9, 2))
        self.assertEqual((stats["ties"], stats["absent"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
