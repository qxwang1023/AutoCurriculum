"""Describe all validation challengers, keeping the frozen ranking intact."""
import os
from time import monotonic

started = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.coverage import initial_choices, summarize, support
from autocurriculum.adapt.design import prepare
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.summaries import observations
from autocurriculum.codec import read_json
from autocurriculum.runtime import exclusive


def fuel(timer):
    context = prepare(timer, "1040")
    folder, cfg, data = context[:3]
    decision = read_json(folder/"choice.json")
    print("Frozen LF winner", decision["winner"])
    previous = None
    counts = defaultdict(Counter)
    rates = defaultdict(Fraction)
    base = {}
    for group, row, _, result in observations(timer, context):
        if group[0] != previous:
            previous = group[0]
            pool = load_pool(timer.root, data, previous, "dev")
        method = row["method"]
        masks = initial_choices(row, cfg["arms"][method]["fuel"], pool)
        rate, tally = summarize(result, masks)
        rates[method] += rate
        counts[method].update(tally)
        key = group[0], row["seed"]
        flags = result["curve"][-1]["bits"]
        if method == "clock":
            base[key] = flags
        else:
            for b, (new, old) in enumerate(zip(flags, base[key], strict=True)):
                for i, (now, was) in enumerate(zip(new, old, strict=True)):
                    if now == was:
                        continue
                    tag = "recovered" if now == "1" else "lost"
                    counts[method][tag+"_"+support(masks[b][i])] += 1
    for method in cfg["order"]:
        print(method, "unique first-choice successes %", round(float(rates[method]*100/len(base)), 6),
              dict(counts[method]))


def teacher(timer):
    context = prepare(timer, "1041")
    folder, cfg = context[:2]
    decision = read_json(folder/"choice.json")
    print("Frozen LT winner", decision["winner"])
    cues, wins = defaultdict(Counter), defaultdict(Counter)
    for group, row, _, result in observations(timer, context):
        method = row["method"]
        cues[method].update(row["reasons"])
        wins[method][group[0]] += sum(bits.count("1") for bits in result["curve"][-1]["bits"])
    for name in cfg["order"]:
        print(name, "raw endpoint successes per partition", list(wins[name].values()), "cues", dict(cues[name]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("panel", choices=("LF", "LT"))
    p.add_argument("--minutes", type=float, default=5)
    args = p.parse_args()
    timer = SeriesBudget(args.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        (fuel if args.panel == "LF" else teacher)(timer)


if __name__ == "__main__":
    main()
