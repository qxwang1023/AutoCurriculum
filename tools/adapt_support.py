"""Reconstruct LD training-only fuel evidence or check saved empirical maps."""
import os
from time import monotonic

started = monotonic()
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.fit import collect_training, observed_minima, old_boundary
from autocurriculum.adapt.calibration import calibrate
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import read_json
from autocurriculum.runtime import exclusive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=4)
    p.add_argument("--inspect", action="store_true")
    a = p.parse_args()
    timer = SeriesBudget(a.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        stats = collect_training(timer)
        print("LD clock", len(stats), "observed states with fuel >= 4,",
              sum(sum(data[::4]) for data in stats.values()), "actions")
        if a.inspect:
            print("height velocity old threshold, first observed success by action, same with greedy suffix")
            clean = observed_minima(stats, clean=True)
            for (h, v), levels in sorted(observed_minima(stats).items()):
                if h <= 16 and -4 <= v <= 1:
                    print(h, v, old_boundary(h, v), levels, clean[h, v])
        n = 0
        for file in sorted((ROOT/"configs/adapt").glob("10??.json")):
            timer.between()
            spec = read_json(file).get("fuel", {})
            if spec.get("kind") == "empirical":
                if spec != calibrate(stats, spec["estimator"], spec.get("filter_by"), spec.get("support")):
                    raise ValueError("fuel fit changed for " + file.stem)
                print(file.stem, len(spec["cuts"]), "changed rows", spec["evidence"])
                n += 1
        print(n, "empirical maps reconstructed from training")


if __name__ == "__main__":
    main()
