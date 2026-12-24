"""Reconstruct LH drop, attainment, shift and every omitted-launch estimate from flags."""
import os
from time import monotonic

started = monotonic()
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from collections import Counter, defaultdict
import csv
from math import lcm, isclose
from pathlib import Path
from statistics import fmean, stdev
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.summaries import observations
from autocurriculum.codec import read_json, hash_file
from autocurriculum.runtime import exclusive, working_set_peak

COUNTS = (107, 89, 71, 53, 35)
GRID = lcm(*COUNTS, *(n-1 for n in COUNTS))
METRICS = {"auc": (0, 40), "end": (1, 1), "strict": (2, 1)}


def match(x, y, field):
    if not isclose(float(x), float(y), abs_tol=1.e-12, rel_tol=1.e-13):
        raise ValueError(f"disagreement on {field} {x} and {y}")


def reader(timer, view, name):
    path = timer.root/"report"/("adapt_"+name+".csv")
    timer.between()
    if hash_file(path) != view["exports"][path.name]:
        raise ValueError("changed table " + name)
    with path.open("r", newline="", encoding="utf8") as fp:
        for j, row in enumerate(csv.DictReader(fp)):
            if j % 512 == 0:
                timer.between()
            yield row


def endpoints(result):
    """Integer success totals at 21 checkpoints. Compare to four fifths before rounding."""
    units = []
    peaks = [0]*5
    for frame in result["curve"]:
        ticks = [(GRID//n)*s.count("1") for n, s in zip(COUNTS, frame["bits"], strict=True)]
        units.append(sum(ticks))
        peaks = [max(a, b) for a, b in zip(peaks, ticks, strict=True)]
    reached = next((2000*j for j in range(2, len(units)) if min(units[j-2:j+1]) >= 4*GRID), None)
    stats = {k: sum(GRID//COUNTS[e["b"]] for e in result["errors"] if e["kind"] == k)/(5*GRID)
             for k in ("strict", "tie", "unvisited")}
    stats.update(auc=sum(a+b for a, b in zip(units, units[1:]))/(200*GRID),
                 end=units[-1]/(5*GRID), b5=ticks[4]/GRID, worst=min(ticks)/GRID,
                 forget=(sum(peaks)-units[-1])/(5*GRID), restricted_steps=40000 if reached is None else reached)
    return reached, stats, ticks


def audit_student(table, row, observations_, costs):
    if (table["learning_sha256"] != row["learning"] or table["steps"] != "40000"
            or table["extra_steps"] != "0"):
        raise ValueError("incorrect student or budget")
    reached, stats, ticks = endpoints(observations_)
    if table["reached"] != ("" if reached is None else str(reached)):
        raise ValueError("three-checkpoint attainment mismatch")
    shift = observations_["shift"]
    if (len(shift) != 5 or sum(map(len, shift)) != 415 or set("".join(shift))-{"0", "1"}):
        raise ValueError("bad height transfer flags")
    n = row["episodes"]
    stats.update(shift=sum(x.count("1")/len(x) for x in shift)/5,
                 teacher_s=costs[1], training_s=costs[0], train_success=sum(row["wins"])/n,
                 length=(40000-row["cut"])/n, draw_count=n+int(bool(row["cut"])),
                 episodes=n, distinct=row["distinct"])
    for field, v in stats.items():
        match(v, table[field], field)
    for b in range(5):
        match(table["end_B"+str(b+1)], ticks[b]/GRID, "bucket")
        for unit, field in (("step", "paid"), ("draw", "draws")):
            exposure = sum(x[b] for x in row[field])/sum(map(sum, row[field]))
            match(table[unit+"_B"+str(b+1)], exposure, unit)
    return reached, stats


def accumulate(target, result):
    """One three-integer cell per position, summed over student seeds."""
    for b, bucket in enumerate(target):
        flags = [p["bits"][b] for p in result["curve"]]
        for history, cell in zip(zip(*flags, strict=True), bucket, strict=True):
            cell[0] += 2*history.count("1")-(history[0] == "1")-(history[-1] == "1")
            cell[1] += history[-1] == "1"
    for e in result["errors"]:
        if e["kind"] == "strict":
            target[e["b"]][e["i"]][2] += 1


def omit(datasets, positions, left, right, field, *, sizes=COUNTS, students=32):
    """Directly remove each position, divide remaining counts by n−1, retain other buckets."""
    grid = lcm(*sizes, *(n-1 for n in sizes))
    index, scale = METRICS[field]
    weight = grid*len(sizes)*students*len(datasets)*scale
    full = positives = 0
    adjustments, votes = Counter(), Counter()
    for split, results in datasets.items():
        diffs = [[x[index]-y[index] for x, y in zip(a, b, strict=True)]
                 for a, b in zip(results[left], results[right], strict=True)]
        if tuple(map(len, diffs)) != tuple(sizes):
            raise ValueError("bad test population")
        rates = [sum(d)*(grid//n) for d, n in zip(diffs, sizes, strict=True)]
        original = sum(rates)
        full += original
        positives += original > 0
        for b, d in enumerate(diffs):
            rest = sum(rates[:b]+rates[b+1:])
            complete = sum(d)
            for key, changing in zip(positions[split][b], d, strict=True):
                adjusted = rest+(complete-changing)*(grid//(len(d)-1))
                adjustments[key] += adjusted-original
                votes[key] += int(adjusted > 0)-int(original > 0)
    omitted = {k: ((full+change)/weight, positives+votes[k]) for k, change in adjustments.items()}
    return full/weight, positives, omitted


def verify_origins(timer, view, datasets, positions):
    population = defaultdict(Counter)
    for split, arms in datasets.items():
        timer.between()
        for method, buckets in arms.items():
            for keys, values in zip(positions[split], buckets, strict=True):
                for k, cell in zip(keys, values, strict=True):
                    population[k, method].update(attempts=32, area_units=cell[0], wins=cell[1], strict_errors=cell[2])
    total = len(population)
    for row in reader(timer, view, "origins"):
        key = tuple(int(row[j]) for j in ("bucket", "height", "speed", "fuel"))
        cell = population.pop((key, row["method"]))
        for field in ("attempts", "wins", "strict_errors"):
            if int(row[field]) != cell[field]:
                raise ValueError("incorrect launch counts")
        n = cell["attempts"]
        match(row["area"], cell["area_units"]/(40*n), "launch area")
        match(row["end"], cell["wins"]/n, "launch success")
    if population or total != 7*view["origins"]["states"]:
        raise ValueError("incomplete per-origin export")


def verify_exclusions(timer, view, datasets, positions):
    expected = {}
    for a, b, field in view["plan"]["primary"]:
        timer.between()
        mean, passed, data = omit(datasets, positions, a, b, field)
        expected[a, b, field] = data
        treatment = view["analysis"]["effects"][a+"-"+b][field]
        if mean != treatment["mean"] or passed != treatment["positive"]:
            raise ValueError("all-launch contrast mismatch")
        summary = view["origins"]["tests"][a+"-"+b][field]
        for i, k in enumerate(("means", "positive")):
            vals = [pair[i] for pair in data.values()]
            if summary[k] != [min(vals), max(vals)]:
                raise ValueError("wrong influence range")
    count = 0
    for row in reader(timer, view, "exclude"):
        key = tuple(int(row[j]) for j in ("bucket", "height", "speed", "fuel"))
        estimate = expected[row["left"], row["right"], row["metric"]].pop(key)
        if (float(row["mean"]), int(row["positive"])) != estimate:
            raise ValueError("omitted-start count or mean differs")
        count += 1
    if any(expected.values()) or count != view["origins"]["states"]*12:
        raise ValueError("omitted-start census incomplete")
    return count


def verify(timer):
    ctx = open_trial(timer, "1042")
    cfg = ctx[1]
    view = read_json(ROOT/"report/adapt.json")
    if view["hashes"]["scores"] != hash_file(ctx[0]/"scores.json"):
        raise ValueError("wrong sealed dataset")
    table = {}
    for r in reader(timer, view, "students"):
        student = r["split"], int(r["seed"]), r["method"]
        if student in table:
            raise ValueError("duplicate student")
        table[student] = r
    data, positions = {}, {}
    grouped = defaultdict(list)
    attained = Counter()
    for group, row, costs, outcome in observations(timer, ctx):
        split, method = group[0], row["method"]
        if split not in data:
            pool = load_pool(ROOT, ctx[2], split, "sealed")
            positions[split] = [[(b+1, *s) for s in starts] for b, starts in enumerate(pool)]
            data[split] = {m: [[[0, 0, 0] for _ in starts] for starts in pool] for m in cfg["order"]}
        student = table.pop((split, row["seed"], method))
        reached, stats = audit_student(student, row, outcome, costs)
        attained[method] += reached is not None
        for field, v in stats.items():
            grouped[method, field, split].append(v)
        accumulate(data[split][method], outcome)
    if table or len(data) != 36:
        raise ValueError("wrong paired sample")
    for m in cfg["order"]:
        overall = view["analysis"]["table"][m]
        if overall["reached"] != attained[m]:
            raise ValueError("lost non-attainers")
        for field in stats:
            values = []
            for split in data:
                students = grouped[m, field, split]
                if len(students) != 32:
                    raise ValueError("missing student")
                values.append(fmean(students))
                match(view["analysis"]["by_split"][m][split][field], values[-1], field)
            match(overall[field]["mean"], fmean(values), field)
            match(overall[field]["sd"], stdev(values), field)
    print("Student and partition tables verified, target counts", dict(attained), flush=True)
    verify_origins(timer, view, data, positions)
    n = verify_exclusions(timer, view, data, positions)
    print("Verified", n, "omitted-launch means and signs,", view["origins"]["states"],
          "distinct starts, peak", working_set_peak(), "seconds", round(monotonic()-started, 2), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=12)
    a = p.parse_args()
    limit = SeriesBudget(a.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        limit.between()
        verify(limit)
