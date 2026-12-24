"""Export and replay each arm of an enrolled LH dyad with the teacher switched off."""
import os
from time import monotonic

start = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.course import create
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import canonical, read_json
from autocurriculum.precision.run import groups, label
from autocurriculum.runtime import exclusive, working_set_peak


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch", help="LH dyad, defaults to the worked example's dyad")
    p.add_argument("--minutes", type=float, default=5)
    args = p.parse_args()
    timer = SeriesBudget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        ctx = open_trial(timer, "1042")
        example = read_json(ctx[0]/"course.json")
        batch = args.batch or example["batch"]
        if batch not in ctx[3]["jobs"]:
            p.error("unknown dyad")
        group = next(g for g in groups(ctx[1]) if label(g) == batch)
        count = 0
        for method in ctx[1]["order"]:
            for seed in group[1:]:
                body = create(timer, ctx, batch, method, seed)
                if (method == example["method"] and seed == example["seed"]
                        and canonical(body) != canonical(example)):
                    raise ValueError("worked sequence differs from regeneration")
                count += 1
        print(count, "courses and 21 checkpoints each,", batch, "peak", working_set_peak(),
              "seconds", round(monotonic()-start, 2), flush=True)


if __name__ == "__main__":
    main()
