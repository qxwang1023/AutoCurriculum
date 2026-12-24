"""Independently reconstruct the ten supplementary W intervals from saved landing bits."""
import os
from time import monotonic

start = monotonic()
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import csv
from collections import Counter, defaultdict
from math import fsum, lcm
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.validation import close
from autocurriculum.codec import hash_file, read_json
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.window.registration import register, setup
from autocurriculum.window.workflow import records

SIZE = (107, 89, 71, 53, 35)
SCALE = 5*lcm(*SIZE)
TERMS = {
    "live-late": (1, 0, -1, 0, 0),
    "late-peer": (0, 0, 1, -1, 0),
    "live-peer": (1, 0, 0, -1, 0),
    "bridge-prior": (0, 1, 0, 0, -1),
    "difference": (1, -1, -1, 0, 1),
}


def weighted(point):
    return sum((SCALE//(5*n))*bits.count("1") for n, bits in zip(SIZE, point["bits"], strict=True))


def verify_effect(timer, terms, metric, observed, last):
    totals = []
    paired = []
    prefix = []
    for split in sorted(terms):
        sample = terms[split]
        if len(sample) != 16:
            raise ValueError("missing paired students")
        changes = [sum(values[j] for values in sample) for j in range(21)]
        if metric == "end":
            whole, partial, weight, scale = changes[-1], changes[last], 1, 1
        else:
            whole = sum(changes[j-1]+changes[j] for j in range(5, 21))
            partial = sum(changes[j-1]+changes[j] for j in range(5, last+1))
            weight, scale = 32, 2*(last-4)
        totals.append(whole)
        prefix.append(partial)
        paired.append(whole/(16*SCALE*weight))
        if paired[-1] != observed["splits"][split]:
            raise ValueError("W split estimate")
    if len(totals) != 36 or set(terms) != set(observed["splits"]):
        raise ValueError("W enrollment count")
    divisor = 576*SCALE
    if (sum(totals)/(divisor*weight) != observed["mean"]
            or sum(prefix)/(divisor*scale) != observed["before_tail"]
            or sum(x > 0 for x in totals) != observed["positive"]
            or sum(x < 0 for x in totals) != observed["negative"]
            or totals.count(0) != observed["ties"]):
        raise ValueError("W arithmetic mismatch")
    rng = Random(2412241051)
    values = []
    for j in range(48000):
        if j % 1024 == 0:
            timer.check()
        values.append(sum(totals[int(rng.random()*36)] for _ in range(36)))
    values.sort()
    for name, index in (("low", 1200), ("high", 46800), ("adjusted_low", 120), ("adjusted_high", 47880)):
        if values[index]/(divisor*weight) != observed[name]:
            raise ValueError("W interval mismatch")


def verify_balance(exposure, view):
    for key, check in view["match"].items():
        a, b = key.split("-")
        adequate = True
        for label in ("draw", "step"):
            left, right = exposure[a, label], exposure[b, label]
            gaps = []
            tv = []
            for j in range(21):
                def fractions(rows):
                    counts = [v[j] if j < 20 else list(map(sum, zip(*v))) for v in rows]
                    return [fsum(x[k]/sum(x) for x in counts)/576 for k in range(5)]
                diff = [abs(x-y) for x, y in zip(fractions(left), fractions(right), strict=True)]
                if j < 20:
                    tv.append(fsum(diff)/2)
                else:
                    gaps = diff
            gap, distance = max(gaps), fsum(tv)/20
            close(gap, check[label]["max_gap"])
            close(distance, check[label]["mean_tv"])
            adequate &= gap <= .015 and distance <= .03
        if adequate != check["bucket_gate"]:
            raise ValueError("W bucket gate")


def verify(timer):
    ctx = setup(timer)
    view = read_json(ROOT/"report/adapt_window.json")
    if any(hash_file(ctx[0]/(k+".json")) != value for k, value in view["hashes"].items()):
        raise ValueError("foreign W report")
    totals = Counter()
    observations = {k: defaultdict(list) for k in TERMS}
    exposure, transfer = defaultdict(list), defaultdict(list)
    students = 0
    overlap = 40000
    order = ("live", "bridge", "late", "peer", "prior")
    for group, rows, results, receipt in records(timer, ctx):
        if receipt["steps"] != 400000 or receipt["extra_steps"] != 0:
            raise ValueError("unequal W budget")
        intended, source = Counter(), Counter()
        for r in rows:
            m = r["method"]
            exposure[m, "draw"].append(r["draws"])
            exposure[m, "step"].append(r["paid"])
            if "peer" in r:
                overlap = min(overlap, 40000-r["peer"]["tail_steps"])
                intended[m] += r["peer"]["donor_draws"]
                transfer[m, "peer"].append(r["peer"])
                transfer[m, "suffix_match"].append(r["exchange"]["suffix_match"])
            else:
                source[m] += r["episodes"]+int(bool(r["cut"]))
        if intended["late"] != intended["peer"] or intended["peer"] != source["live"] or intended["prior"] != source["bridge"]:
            raise ValueError("W pair changed planned sample count")
        for seed in group[1:]:
            by_method = {r["method"]: r["curve"] for r in results if r["seed"] == seed}
            if any(by_method[m][:5] != by_method["live"][:5] for m in order if m != "peer"):
                raise ValueError("W opening mismatch")
            for method, curve in by_method.items():
                for j, frame in enumerate(curve):
                    for b, flags in enumerate(frame["bits"]):
                        totals[method, j, b] += flags.count("1")
            matrix = [[weighted(p) for p in by_method[m]] for m in order]
            for name, coeffs in TERMS.items():
                series = [sum(c*x for c, x in zip(coeffs, frame, strict=True))
                          for frame in zip(*matrix, strict=True)]
                observations[name][group[0]].append(series)
            students += 1
    if students != 576 or overlap != view["common_steps"] or view["last_common"] != (overlap//2000)*2000:
        raise ValueError("W exposure sample")
    timer.between()
    with (ROOT/"report/adapt_window_curves.csv").open(encoding="utf8", newline="") as fp:
        entries = csv.DictReader(fp)
        for method in order:
            table = view["table"][method]
            for j in range(21):
                item = next(entries)
                if item["method"] != method or int(item["step"]) != 2000*j:
                    raise ValueError("W chart order")
                rates = [totals[method, j, b]/(576*n) for b, n in enumerate(SIZE)]
                close(fsum(rates)/5, table["macro"][j])
                close(fsum(rates)/5, float(item["macro"]))
                for b, rate in enumerate(rates):
                    close(rate, table["by_bucket"][j][b])
                    close(rate, float(item["B"+str(b+1)]))
        if next(entries, None) is not None:
            raise ValueError("extra W chart point")
    verify_balance(exposure, view)
    for (m, kind), rows in transfer.items():
        if len(rows) != 576:
            raise ValueError("W missing schedule")
        avg = fsum(min(r["donor_draws"], r["draws"])/max(r["donor_draws"], r["draws"]) for r in rows)/576
        tv = fsum(r["task_tv"] for r in rows)/576
        target = view["transfers"][m][kind]
        close(avg, target["overlap"])
        close(tv, target["task_tv"])
        if (avg >= .97 and tv <= .03) != target["adequate"]:
            raise ValueError("W transfer gate")
    for name, terms in observations.items():
        for metric in ("post_area", "end"):
            timer.between()
            verify_effect(timer, terms, metric, view["effects"][name][metric], overlap//2000)
        print("Confirmed arithmetic", name, flush=True)
    print("W verified 576 students x 5 arms, 10 intervals, prefix and exposure controls, peak", working_set_peak(),
          "seconds", round(monotonic()-start, 2), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=15)
    args = p.parse_args()
    timer = SeriesBudget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        if not (ROOT/"runs/1050/manifest.json").is_file():
            raise ValueError("no W registration to verify")
        register(timer)
        verify(timer)


if __name__ == "__main__":
    main()
