"""Reproduce the first changed practice choice of an enrolled residual teacher."""
import os
from time import monotonic

started = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.lesson import explain
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.runtime import exclusive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", nargs="?", default="1020")
    p.add_argument("--method", default="live")
    p.add_argument("--minutes", type=float, default=4)
    a = p.parse_args()
    timer = SeriesBudget(a.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        ctx = open_trial(timer, a.run)
        ref = open_trial(timer, "1001") if ctx[1]["panel"] == "LD" else ctx
        if a.method not in ctx[1]["order"] or ctx[1]["arms"][a.method]["mode"] != "live":
            p.error("specify a live residual teacher")
        result = explain(timer, ctx, a.method, ref if a.method != "joint" else None)
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
