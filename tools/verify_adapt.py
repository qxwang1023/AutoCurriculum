"""Independent checks of the LH bootstrap, exposures and saved flight evidence."""
import os
from time import monotonic

started = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from collections import Counter, defaultdict
from math import fsum
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.registration import load_pool, register
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.summaries import observations
from autocurriculum.adapt.validation import UNIT, close, exact_units, verify_events, verify_interval
from autocurriculum.codec import hash_file, read_json
from autocurriculum.runtime import exclusive, working_set_peak


def shares(matrix):
    total = sum(matrix)
    return [n/total for n in matrix]


def mean(rows):
    return [fsum(column)/len(rows) for column in zip(*rows, strict=True)]


def audit_exposure(stats, exposure, transfers, limits):
    for comparison, observed in stats["match"].items():
        a, b = comparison.split("-")
        adequate = True
        for unit in ("step", "draw"):
            left, right = exposure[a, unit], exposure[b, unit]
            by_a = mean([shares(list(map(sum, zip(*v)))) for v in left])
            by_b = mean([shares(list(map(sum, zip(*v)))) for v in right])
            gap = max(abs(x-y) for x, y in zip(by_a, by_b, strict=True))
            distances = []
            for j in range(20):
                v = mean([shares(m[j]) for m in left])
                w = mean([shares(m[j]) for m in right])
                distances.append(fsum(abs(x-y) for x, y in zip(v, w, strict=True))/2)
            tv = fsum(distances)/20
            close(tv, observed[unit]["mean_tv"])
            close(gap, observed[unit]["max_gap"])
            for x, y in zip(distances, observed[unit]["windows"], strict=True):
                close(x, y)
            adequate &= tv <= limits["max_mean_tv"] and gap <= limits["max_gap"]
        if b in ("peer", "shadow"):
            records = transfers[b]
            if len(records) != 1152:
                raise ValueError("unpaired schedules")
            coverage = fsum(min(p["draws"], p["donor_draws"])/max(p["draws"], p["donor_draws"])
                            for p in records)/len(records)
            task_tv = fsum(r["task_tv"] for r in records)/len(records)
            close(coverage, observed["peer"]["overlap"])
            close(task_tv, observed["peer"]["task_tv"])
            adequate &= coverage >= limits["min_overlap"] and task_tv <= limits["max_task_tv"]
        if adequate != observed["adequate"]:
            raise ValueError("incorrect practice balance gate")


def verify(timer):
    context = open_trial(timer, "1042")
    folder, cfg, data, meta, plan = context
    view = read_json(timer.root/"report/adapt.json")
    stats = view["analysis"]
    if view["hashes"]["scores"] != hash_file(folder/"scores.json"):
        raise ValueError("report belongs to another inventory")
    exposure = defaultdict(list)
    transfers = defaultdict(list)
    totals = defaultdict(Counter)
    by_split = defaultdict(Counter)
    n = 0
    previous = None
    for group, row, costs, result in observations(timer, context):
        split = group[0]
        if split != previous:
            previous = split
            pool = load_pool(timer.root, data, split, "sealed")
        method = row["method"]
        checks = verify_events(pool, result)
        by_split[split, method].update(exact_units(result))
        totals[method].update(checks)
        exposure[method, "step"].append(row["paid"])
        exposure[method, "draw"].append(row["draws"])
        if "peer" in row:
            transfers[method].append(row["peer"])
        n += 1
        if n % 896 == 0:
            print(n, "students verified", flush=True)
    if n != 8064:
        raise ValueError("wrong sample size")
    for name in plan["methods"]:
        timer.between()
        t = stats["table"][name]
        for field, unit in UNIT.items():
            overall = sum(by_split[s, name][field] for s in cfg["splits"])/(1152*unit)
            close(t[field]["mean"], overall)
        for kind in ("strict", "unvisited", "tie"):
            if t["counts"][kind] != totals[name][kind]:
                raise ValueError("wrong error count")
        if totals[name]["trajectories"] != 21*35*1152 or totals[name]["burn"] != t["burn"]:
            raise ValueError("incomplete B5 census")
    for a, b, field in plan["primary"]:
        timer.between()
        changes = {s: by_split[s, a][field]-by_split[s, b][field] for s in cfg["splits"]}
        verified = verify_interval(changes, field, 32, stats["effects"][a+"-"+b][field],
                                   plan["analysis"], timer.check)
        print(a, b, field, verified["verdict"], verified["positive"], flush=True)
    timer.between()
    audit_exposure(stats, exposure, transfers, plan["match"])
    for name, expected in view["exports"].items():
        timer.between()
        if Path(name).name != name or not name.startswith("adapt_"):
            raise ValueError("unexpected export")
        if hash_file(timer.root/"report"/name) != expected:
            raise ValueError("different export "+name)
    print("Verified", n, "students,", n*21*35, "recorded B5 flights, 12 primary tests,",
          len(stats["match"]), "exposure comparisons, peak", working_set_peak(),
          "seconds", round(monotonic()-started, 2), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=20)
    a = p.parse_args()
    timer = SeriesBudget(a.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        if not (ROOT/"runs/1000/manifest.json").is_file():
            raise ValueError("no registration to check")
        register(timer)
        verify(timer)


if __name__ == "__main__":
    main()
