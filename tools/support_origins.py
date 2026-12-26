"""Inspect entry opportunities in the two SC rows using recorded training lists.

This descriptive check is separate from all registered tests. It never constructs a
student, chooses a move, re-scores a policy or opens an evaluation roster.
"""
import os

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

from collections import Counter
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import hash_file
from autocurriculum.runtime import exclusive
from tools.support_crosscheck import certified, require


def levels(fuel, h):
    """Independent reading of just the three specified maps at v = -4."""
    require(h in (14, 15), "unknown row")
    kind = fuel["kind"]
    if kind == "energy":
        require(fuel == dict(kind="energy", bias=1, height=4, speed=2, offset=2, low=4, minimum=4),
                "different reference map")
    else:
        require(kind in ("empirical", "neighbor"), "different experimental map")
    overrides = [t for x, v, t in fuel.get("cuts", []) if (x, v) == (h, -4)]
    require(len(overrides) < 2 and all((x, v) != (h, -4) for x, v, _, _ in fuel.get("links", [])),
            "unexpected link or duplicate cutoff at this descent")
    threshold = overrides[0] if overrides else next(f for f in range(4, 25) if (f+2)**2 >= 4*h+33)
    return [f for f in range(4, 25) if (f >= threshold) == (8 >= threshold)]


def launches(pool, h, eligible):
    starts = [f for bucket in pool for x, v, f in bucket if (x, v) == (h, -4)]
    require(len(starts) == len(set(starts)) and all(f > 8 for f in starts),
            "duplicate, held-out or physically inconsistent launch")
    return {f for f in starts if f in eligible}


def visits(item, group, available):
    reserve = int(item["actual_fuel"])
    n, initial = int(item["attempts"]), int(item["at_launch"])
    require(reserve in group and 0 <= initial <= n and (not initial or reserve in available),
            "reported update could not have come from the indicated training launch")
    return Counter(assigned=initial, arrived=n-initial, exact_updates=n if reserve == 8 else 0)


def records(path, exports, name):
    file = path/"report"/name
    require(hash_file(file) == exports[name], "unexpected observation table")
    with file.open(encoding="utf8", newline="") as handle:
        yield from csv.DictReader(handle)


def inspect(timer):
    timer.between()
    base = timer.root
    exports = certified(base/"report/support_ready.json")["files"]
    body = certified(base/"report/support.json", exports["support.json"])
    result = body["panels"]["SC"]
    for study in body["panels"].values():
        folder = base/"runs"/study["number"]
        for name in ("scores", "lock", "config", "manifest"):
            require(hash_file(folder/(name+".json")) == study["source"][name], "wrong source study")
    require(result["number"] == "1143" and body["attribution"], "complete SC attribution required")
    cfg = certified(base/"runs/1143/config.json", result["source"]["config"], None)
    registry = base/"runs/1100"
    assignment = certified(registry/"manifest.json", field="identity")
    require(body["assignment"]["identity"] == assignment["identity"], "different assignment")
    labels = [(m, h) for m in cfg["order"] for h in (14, 15)]
    fuel = {(m, h): levels(cfg["arms"][m]["fuel"], h) for m, h in labels}
    inventory = {}
    for split in cfg["splits"]:
        timer.between()
        expected = assignment["splits"][split]["archives"]["train"]
        pool = certified(registry/split/"train.json.gz", expected, None)
        require(sum(map(len, pool)) == 1072, "wrong training roster")
        for m, h in labels:
            inventory[m, h, split] = launches(pool, h, fuel[m, h])
    seen = set()
    outcomes = {key: Counter() for key in labels}
    by_student = {}
    for x in records(base, exports, "support_evidence.csv"):
        m, h, s, student = x["method"], int(x["h"]), x["split"], int(x["seed"])
        key = m, h, s, student
        require(student in cfg["splits"][s] and key not in seen and x["v"] == "-4" and x["f"] == "8",
                "unexpected or duplicate student")
        seen.add(key)
        by_student[key] = Counter()
        won, chosen, mask = int(x["landed"]), int(x["thrust"]), int(x["mask"])
        require(not won or chosen == 15-h, "successful opening conflicts with the descent bound")
        outcomes[m, h].update(wins=won, firm=won*int(mask in (1, 2, 4)),
                              ties=won*int(mask not in (0, 1, 2, 4)), default=won*int(mask == 0))
    require(len(seen) == 960, "incomplete student coverage")
    for i, x in enumerate(records(base, exports, "support_updates.csv")):
        if not i % 256:
            timer.between()
        m, h, s, student = x["method"], int(x["h"]), x["split"], int(x["seed"])
        by_student[m, h, s, student].update(visits(x, fuel[m, h], inventory[m, h, s]))
    print("course,height,group,eligible min/max,assigned,in-flight,exact,firm,tie wins,default wins,total wins")
    for m, h in labels:
        timer.between()
        counts = [len(inventory[m, h, s]) for s in cfg["splits"]]
        observed = [c for (which, height, _, _), c in by_student.items() if (which, height) == (m, h)]
        require(len(observed) == 96, "missing students")
        t = Counter()
        for c in observed:
            t.update(c)
        t.update(with_assigned=sum(c["assigned"] > 0 for c in observed),
                 with_arrived=sum(c["arrived"] > 0 for c in observed),
                 only_arrived=sum(c["arrived"] > 0 and not c["assigned"] for c in observed))
        actual = body["attribution"]["totals"][m][str(h)]
        require(all(actual[k] == t[k] for k in ("assigned", "arrived", "exact_updates", "with_arrived",
                                                 "with_assigned", "only_arrived")), "incorrect entry count")
        q = outcomes[m, h]
        check = result["cases"][m]["targets"][str(h)]
        require((q["wins"], q["firm"], q["ties"], q["default"]) ==
                (check["wins"], check["firm"], check["tied_wins"], check["default_wins"]), "different wins")
        print(m, h, f"{min(fuel[m,h])}-{max(fuel[m,h])}", f"{min(counts)}/{max(counts)}",
              t["assigned"], t["arrived"], t["exact_updates"], q["firm"], q["ties"], q["default"], q["wins"],
              sep=",")


if __name__ == "__main__":
    with exclusive(ROOT):
        inspect(SeriesBudget(5, ROOT, allow_acceptance=True))
