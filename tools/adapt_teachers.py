"""Read saved LD outcomes and actual teaching cues without replaying training."""
import os
from time import monotonic

start = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.design import prepare
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.selection import teacher
from autocurriculum.adapt.summaries import collect, summarize_all
from autocurriculum.feedback.metrics import balance
from autocurriculum.runtime import exclusive


def describe(timer, number, reference):
    ctx = prepare(timer, number)
    arm, peer = ("bridge", "donor") if number == "1001" else ("live", "peer")
    if ctx[1]["panel"] != "LD" or arm not in ctx[1]["order"]:
        raise ValueError("specify a discovery teacher or 1001")
    tags = Counter()

    def visit(group, row, result, measured):
        if row["method"] == arm:
            tags.update(row["reasons"])

    rows, pairs = collect(timer, ctx, visit)
    summary = summarize_all(ctx[1], rows)
    summary["panel"] = "LD"
    fixed = reference or summary
    data = summary["table"][arm]
    scores = teacher(summary, fixed, arm, peer)
    print(number, "LD rank", round(float(Fraction(scores["score"])), 8), "cues", dict(tags))
    for name, target in [(peer, summary), ("clock", fixed)]:
        other = target["table"][name]
        match = balance(data, other, ctx[-1]["match"], pairs.get(name))
        diff = [a-b for a, b in zip(data["macro"], other["macro"], strict=True)]
        early = sum(x+y for x, y in zip(diff[:4], diff[1:5], strict=True))/40
        print(name, "area total/first 8k", round(data["auc"]["mean"]-other["auc"]["mean"], 7),
              round(early, 7), "end pp", round(100*diff[-1], 5), "match", match["adequate"],
              "largest step gap pp", round(100*match["step"]["max_gap"], 4))
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("teachers", nargs="*")
    p.add_argument("--minutes", type=float, default=5)
    a = p.parse_args()
    timer = SeriesBudget(a.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        baseline = describe(timer, "1001", None)
        for n in a.teachers:
            if not n.isdecimal() or not 1020 <= int(n) <= 1039:
                raise ValueError("specify discovery IDs 1020 through 1039")
            describe(timer, n, baseline)


if __name__ == "__main__":
    main()
