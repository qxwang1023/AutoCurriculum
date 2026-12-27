"""Focused tests for execution order and historical readers. No training commands."""
import os
from pathlib import Path
import sys
from time import monotonic
import unittest

START = monotonic()
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget


def jobs():
    """Keep the code paths that create and update students out of this test selection."""
    for family in ("test_orders*", "test_support*"):
        for path in sorted((ROOT/"tests").glob(family+".py")):
            yield "tests." + path.stem
    yield from ("tests.test_report", "tests.test_report_resume", "tests.test_metrics.Statistics",
                "tests.test_world.Feasibility")
    for method in ("zero_fuel", "last_tick_braking", "discrete_state", "fast_exact_impact",
                   "cross_ground_on_last_tick", "ceiling_and_timeout", "conservation_and_bounds",
                   "partial_bins"):
        yield "tests.test_world.Dynamics.test_"+method


def main():
    total, missed, failed = 0, 0, 0
    clock = ReplayBudget(10, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        clock.begin()
        for key in jobs():
            with clock.batch():
                test = unittest.defaultTestLoader.loadTestsFromName(key)
                result = unittest.TextTestRunner(stream=sys.stdout, verbosity=0).run(test)
                total += result.testsRun
                missed += len(result.skipped)
                failed += not result.wasSuccessful()
                print(key, result.testsRun, "tests", result.skipped, flush=True)
    print(total, "tests,", missed, "skipped,", failed, "failing groups, elapsed",
          round(monotonic()-START, 3), "longest", round(clock.max_elapsed, 3), "peak", working_set_peak())
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
