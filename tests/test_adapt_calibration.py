"""Action-blind calibration and the interaction with the pooled filter."""
from unittest import TestCase

from autocurriculum.adapt.calibration import calibrate


class CalibrationTests(TestCase):
    def test_one_step_limit_and_classical_ablation(self):
        counts = {(9, 0, 4): [12, 1, 0, 0] + [0]*8,
                  (10, -2, 9): [0]*8 + [9, 2, 1, 1],
                  (14, -3, 7): [8, 1, 0, 0, 5, 0, 0, 0, 5, 0, 0, 0],
                  (14, -3, 8): [0]*4 + [12, 7, 3, 3] + [0]*4,
                  (15, -4, 9): [0]*12}
        estimator = dict(direction="up")
        common = dict(mode="upper", percent=50)
        self.assertEqual(calibrate(counts, estimator, common)["cuts"], [[14, -3, 8]])
        self.assertEqual(calibrate(counts, estimator, support="observed")["cuts"],
                         [[9, 0, 4], [10, -2, 6]])
        self.assertEqual(calibrate(counts, estimator, support="lower")["cuts"], [[9, 0, 4]])
        self.assertEqual(calibrate(counts, estimator, common, "combine")["cuts"],
                         [[9, 0, 4], [10, -2, 6], [14, -3, 8]])
        with self.assertRaises(ValueError):
            calibrate(counts, estimator, support="unsupported")
