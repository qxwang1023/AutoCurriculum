"""Read how often each cue was used and where live practice differed from transfer."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import fmean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.feedback.metrics import balance, paired_values
from autocurriculum.runtime import exclusive
from autocurriculum.support.design import prepare
from autocurriculum.support.registry import CHALLENGE, pools
from autocurriculum.support.results import collect, summaries


def diagnostics(timer, tag):
    ctx = prepare(timer, tag)
    if ctx.cfg["panel"] not in ("SD", "ST"):
        raise ValueError("teacher diagnostic restricted to development and validation")
    expected = "dev"
    saved, cases = {}, {}

    def see(group, row, result, item):
        name = group[0]
        m = row["method"]
        if name not in saved:
            saved[name] = pools(timer.root, ctx.data, name, expected)[4]
        launches = saved[name]
        endpoint = result["curve"][-1]["bits"][4]
        for s in CHALLENGE:
            if list(s) not in launches:
                continue
            i = launches.index(list(s))
            mask = int(result["flights"][-1][i][0])
            cases.setdefault((m, s), Counter())[mask, int(endpoint[i])] += 1

    rows, peers = collect(timer, ctx, visit=see)
    summary = summaries(rows)["table"]
    print("Panel", tag, len(saved))
    for name, records in peers.items():
        m = ctx.cfg["arms"][name]["donor"]
        stats = summary[m]
        print(m, "decisions", stats["reasons"])
        print("match", balance(stats, summary[name], ctx.plan["match"], records)["adequate"],
              "shared", round(fmean(p["overlap"] for p in records), 5))
        for k in ("auc", "end"):
            values, pairs = paired_values(rows[m], rows[name], k)
            print(k, "split means in percentage points", [round(100*float(v), 4) for v in values.values()],
                  "n +/-", sum(v > 0 for v in pairs.values()), sum(v < 0 for v in pairs.values()))
        for s in CHALLENGE:
            print(s, *(f"{mth} {dict(sorted(cases.get((mth, s), {}).items()))}" for mth in (m, name)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", nargs="+")
    args = parser.parse_args()
    with exclusive(ROOT):
        budget = SeriesBudget(4, ROOT, allow_acceptance=True)
        for number in args.number:
            diagnostics(budget, number)
