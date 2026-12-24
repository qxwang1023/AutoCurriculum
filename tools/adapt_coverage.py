"""Which LD fuel-map gains have a unique learned preference at the launch?"""
import os
from time import monotonic

start = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.coverage import initial_choices, summarize, support
from autocurriculum.adapt.design import prepare
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.summaries import observations
from autocurriculum.runtime import exclusive


def review(timer, number, baseline):
    if number not in {str(i) for i in range(1001, 1020)}:
        raise ValueError("use an LD fuel study")
    ctx = prepare(timer, number)
    method = "clock" if number == "1001" else "cut"
    arm = ctx[1]["arms"][method]
    rates, totals, changes = [], Counter(), Counter()
    improved, lost = Counter(), Counter()
    previous = None
    for group, row, cost, result in observations(timer, ctx):
        if row["method"] != method:
            continue
        if previous != group[0]:
            previous = group[0]
            pool = load_pool(timer.root, ctx[2], previous, "dev")
        masks = initial_choices(row, arm["fuel"], pool)
        rate, counts = summarize(result, masks)
        rates.append(rate)
        totals.update(counts)
        key = group[0], row["seed"]
        flags = result["curve"][-1]["bits"]
        if method == "clock":
            baseline[key] = flags
        else:
            for b, (new, old) in enumerate(zip(flags, baseline[key], strict=True)):
                for i, (now, was) in enumerate(zip(new, old, strict=True)):
                    if now != was:
                        tag = "recovered" if now == "1" else "lost"
                        changes[tag+"_"+support(masks[b][i])] += 1
                        (improved if now == "1" else lost)[tuple(pool[b][i])] += 1
    print(number, "unique-first-choice successes %",
          round(float(100*sum(rates)/len(rates)), 5), dict(totals), flush=True)
    if method == "cut":
        print("changes by new first choice", dict(changes))
        print("recovered", improved.most_common(6))
        print("lost", lost.most_common(6), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", nargs="+")
    p.add_argument("--minutes", type=float, default=6)
    args = p.parse_args()
    timer = SeriesBudget(args.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        baseline = {}
        review(timer, "1001", baseline)
        for num in args.runs:
            review(timer, num, baseline)


if __name__ == "__main__":
    main()
