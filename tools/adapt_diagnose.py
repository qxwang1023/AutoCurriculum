"""Inspect development failures against completed LD training evidence."""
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
from autocurriculum.adapt.design import prepare
from autocurriculum.adapt.fit import collect_training, observed_minima, old_boundary
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.summaries import observations
from autocurriculum.runtime import exclusive


def review(timer, number, method, count, evidence):
    if number == "1042":
        raise ValueError("no confirmation data during development")
    context = prepare(timer, number)
    folder, cfg, data = context[:3]
    if method not in cfg["arms"] or cfg["panel"] == "LH":
        raise ValueError("invalid development arm")
    missed, mistakes, details, reasons = Counter(), Counter(), Counter(), Counter()
    previous = None
    total = 0
    for group, row, _, result in observations(timer, context):
        if row["method"] != method:
            continue
        if group[0] != previous:
            previous = group[0]
            pool = load_pool(timer.root, data, previous, "dev")
        total += 1
        reasons.update(row["reasons"])
        for e in result["errors"]:
            state = tuple(e["state"])
            origin = tuple(pool[e["b"]][e["i"]])
            missed[origin] += 1
            mistakes[state] += 1
            details[(e["first"] == 1, e["kind"], e["action"], tuple(e["possible"]))] += 1
    print(number, method, total, "students,", missed.total(), "misses")
    print("origins", missed.most_common(count))
    print("at launch, type, action, viable", details.most_common(count))
    print("reasons", reasons)
    print("first irreversible state, failures, old boundary, LD minimum successful reserves")
    for s, n in mistakes.most_common(count):
        h, v, _ = s
        print(s, n, old_boundary(h, v), evidence.get((h, v)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run")
    p.add_argument("method")
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--minutes", type=float, default=5)
    a = p.parse_args()
    timer = SeriesBudget(a.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        evidence = observed_minima(collect_training(timer))
        review(timer, a.run, a.method, a.count, evidence)


if __name__ == "__main__":
    main()
