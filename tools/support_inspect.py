"""Inspect fixed development observations and individual launch decisions."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.runtime import exclusive
from autocurriculum.support.design import prepare
from autocurriculum.support.evaluate import action, classify
from autocurriculum.support.registry import CHALLENGE, pools
from autocurriculum.support.results import observations


def inspect(timer, number):
    ctx = prepare(timer, number)
    if ctx.sealed:
        raise ValueError("only development probes may be inspected")
    mistakes = defaultdict(Counter)
    seen = defaultdict(Counter)
    outcomes = {}
    default = defaultdict(Counter)
    which = defaultdict(list)
    previous = None
    for group, row, result, item in observations(timer, ctx):
        name = group[0]
        if previous != name:
            previous = name
            pool = pools(timer.root, ctx.data, name, "dev")
            for s in CHALLENGE:
                if list(s) in pool[4]:
                    which[s].append(name)
        m = row["method"]
        decisions = result["flights"][-1]
        flags = result["curve"][-1]["bits"]
        for b, bucket in enumerate(pool):
            for i, start in enumerate(bucket):
                key = name, row["seed"], *start
                outcomes.setdefault(m, {})[key] = int(flags[b][i])
                if (b, i) in result["missing"] and flags[b][i] == "1":
                    default[m][tuple(start), classify(result["missing"][b, i])] += 1
                if b == 4:
                    launch = decisions[i]
                    kind = classify(int(launch[0]))
                    won = int(flags[b][i])
                    seen[m, tuple(start)][kind, action(int(launch[0])), won] += 1
        for e in result["errors"]:
            launch = tuple(pool[e["b"]][e["i"]])
            mistakes[m][launch, e["first"], tuple(e["state"]), e["action"], e["kind"]] += 1
    print("SD/SF/ST", number, dict(which))
    for m, trials in outcomes.items():
        print(m, "success", sum(trials.values()), "of", len(trials))
        print("  Nonunique successes", sum(default[m].values()), default[m].most_common(12))
        for k, n in mistakes[m].most_common(8):
            print("  ", n, k)
        for s in CHALLENGE:
            print("  ", s, sorted(seen[m, s].items()))
    return outcomes


def main(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("numbers", nargs="+")
    args = p.parse_args(argv)
    timer = SeriesBudget(4, ROOT, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        for tag in args.numbers:
            inspect(timer, tag)


if __name__ == "__main__":
    main(sys.argv[1:])
