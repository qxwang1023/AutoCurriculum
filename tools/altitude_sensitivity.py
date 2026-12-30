"""Exercise every high-grid omission on generated masks or audit a published report."""

import argparse
from pathlib import Path
from random import Random
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude import sensitivity
from autocurriculum.altitude.capacity import WIDTHS
from autocurriculum.altitude.coverage import Band, Slots
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.altitude.protocol import Budget, PLAN
from autocurriculum.altitude.weighting import Draws
from autocurriculum.codec import canonical, read_json
from autocurriculum.replication.enrollment import require
from autocurriculum.runtime import exclusive, working_set_peak


def synthetic(timer, excluded):
    """Deliberately varied counts, without a single student, policy or launch simulation."""
    with timer.batch():
        draws = Draws(read_json(ROOT / PLAN)["primary"]["resampling"], timer.check)
        sample = Band("high", "NH", WIDTHS)
        random = Random(3402)
        groups = launches(HIGH)
    for i, split in enumerate(sample.names):
        with timer.batch():
            slots = Slots(groups)
            for j in range(20):
                timer.check()
                for b, starts in enumerate(groups):
                    for state in starts:
                        u = random.random()
                        a = 63 if u < (i%7 + 1) / 8 else random.randrange(63)
                        p = 63 if random.random() < (state[2]+1) / 26 else random.randrange(63)
                        slots.add(j, b, state, (a, p))
            sample.add(split, slots)
    output = sample.report(timer, draws)
    with timer.batch():
        result = sensitivity.audit(output, excluded, timer.check)
        require(len(result) == 36, "incomplete omission audit")
        print("Synthetic checks only | slots", 36 * 20 * sum(WIDTHS),
              "| pooled audit B in memory", len(canonical(output)), flush=True)
        print("Omission counts including any unchanged conditions",
              {k: len(v) if isinstance(v, list) else 1 for k, v in output["omissions"].items()},
              "| bucket", len(output["buckets"]), flush=True)
    with timer.batch():
        parts = [row.parts for row in sample.points.values()]
        n = sensitivity.transient(output, parts, excluded, timer.check)
        print("Independent 64000-draw interval checks", n, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published", action="store_true",
                        help="audit real marginal tables after publication instead of the fixture")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive():
        timer.begin()
        with timer.batch():
            excluded = set(map(tuple, read_json(ROOT / "configs/altitude-history.json")["archives"]["high_cutoffs"]))
        if args.published:
            with timer.batch():
                from autocurriculum.altitude.estimation import published
                from autocurriculum.altitude.evidence import Store
                from autocurriculum.altitude.protocol import Program
                published(Store(Program.open(timer)))
                panels = read_json(ROOT / "report/altitude.json")["panels"]
            for cohort in ("NH", "SH"):
                with timer.batch():
                    data = panels[cohort]["bands"]["high"]
                    require(data["cohort"] == cohort, "mixed population")
                    recovered = sensitivity.audit(data, excluded, timer.check)
                    print(cohort, "coordinate, condition and dyad audits passed | splits", len(recovered))
        else:
            synthetic(timer, excluded)
        print("Seconds", round(monotonic()-start, 3), "| batches", timer.batches,
              "| longest s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
