"""Cross-check a small, bounded sample of actual LD receipts in a checkout."""
from unittest import TestCase

from autocurriculum.adapt.design import prepare
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.summaries import observations, measure
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.validation import exact_units, UNIT, verify_events
from autocurriculum.codec import ROOT


class RecordedBatches(TestCase):
    def test_saved_results_balance_against_integer_arithmetic(self):
        timer = SeriesBudget(2, allow_acceptance=True)
        for number in ("1001", "1040", "1020"):
            if not (ROOT/"runs"/number/"scores.json").is_file():
                self.skipTest("requires shared development data")
            context = prepare(timer, number)
            group, row, times, result = next(observations(timer, context))
            metrics = measure(group[0], row, times, result, context[1]["target"])
            units = exact_units(result)
            self.assertTrue(all(float(metrics["exact"][k]) == v/UNIT[k] for k, v in units.items()))
            pool = load_pool(ROOT, context[2], group[0], "dev")
            counts = verify_events(pool, result)
            self.assertEqual(metrics["counts"]["strict"], counts["strict"])
            self.assertEqual(metrics["burn"], counts["burn"])
