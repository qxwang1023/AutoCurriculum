"""Independent checks of the published tables and recorded outcomes. No learner calls."""
import argparse
import csv
from datetime import datetime
from hashlib import sha256
import math
import os
from pathlib import Path
from random import Random
import re
from statistics import mean, median, stdev
import sys

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.batches import load_manifest, load_pool, paths, receipt_for, run_path
from autocurriculum.codec import ROOT, hash_file, read_json
from autocurriculum.runtime import Budget, exclusive, Pause, working_set_peak
from autocurriculum.sealed import read_lock, read_score, complete_scores, lock_material
from tools.sync_readmes import sync


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def equal(x, y, label):
    if x is None or y is None:
        check(x is y, label)
    elif not math.isclose(x, y, abs_tol=2e-12, rel_tol=1e-12):
        raise ValueError(f"{label} {x} != {y}")


class PublishedTables:
    """Consume each row exactly once, with no dependency on CSV row order."""
    def __init__(self):
        student = ("run", "method", "seed")
        comparison = ("scope", "left_minus_right")
        keys = {
            "seeds": student, "curves": (*student, "step"),
            "sampling": (*student, "from_inclusive"),
            "intervention": student, "recovery": (*student, "steps_since_release"),
            "paired": (*comparison, "metric"), "paired_areas": (*comparison, "seed")
        }
        self.pending, self.count = {}, 0
        for name, columns in keys.items():
            rows = self.pending[name] = {}
            with (ROOT/"report"/(name+".csv")).open(encoding="utf-8-sig", newline="") as fp:
                for row in csv.DictReader(fp):
                    key = tuple(row.pop(c) for c in columns)
                    check(key not in rows, f"duplicate {name} key {key}")
                    rows[key] = row
                    self.count += 1

    def compare(self, name, key, expected):
        row = self.pending[name].pop(tuple(map(str, key)))
        check(row.keys() == expected.keys(), f"unexpected columns for {name}")
        for col, value in expected.items():
            equal(float(row[col]) if row[col] else None, value, f"{name} {key} {col}")

    def finish(self):
        for name, remaining in self.pending.items():
            check(not remaining, f"unchecked rows in {name}")
        print(f"Verified all {self.count:,} rows across {len(self.pending)} CSV tables.")


def bucket_fields(values):
    return {f"B{i}": value for i, value in enumerate(values, 1)}


def integral(series):
    """Equal spacing was fixed before training. Give half weight to endpoints."""
    return (sum(series[1:-1]) + (series[0] + series[-1]) / 2) / (len(series)-1)


def trace(start, commands, bit):
    """Inspect recorded actions algebraically. No policy inference or new selection."""
    h, v, available = start
    spent = 0
    for t, letter in enumerate(commands, 1):
        check(letter in "012", "invalid thrust")
        spent += int(letter)
        check(spent <= available, "fuel overdraw")
        speed = v + spent - t
        h += speed
        if h <= 0 or h > 40 or t == 24:
            check(t == len(commands), "commands after terminal event")
            check((h <= 0 and speed >= -1) == (bit == "1"), "held-out bit and action log disagree")
            return
    raise ValueError("record ends before terminal event")


def balanced(row, counts):
    check([len(g) for g in row["bits"]] == counts, "bucket cardinality mismatch")
    check(set("".join(row["bits"])) <= set("01"), "non-binary outcome")
    return [sum(map(int, g)) / len(g) for g in row["bits"]]


def recompute(rows, counts, csv_tables=None, key=None, areas=None):
    series = [balanced(r, counts) for r in rows]
    curve = [sum(v) / 5 for v in series]
    area = integral(curve)
    if csv_tables is not None:
        areas[key] = list(map(integral, zip(*series)))
        for i, row in enumerate(rows):
            loss = mean(max(c) - c[-1] for c in zip(*series[:i+1]))
            csv_tables.compare("curves", (*key, row["step"]),
                               dict(macro=curve[i], forgetting=loss, **bucket_fields(series[i])))
    peaks = [max(col) for col in zip(*series)]
    drop = sum(a-b for a,b in zip(peaks, series[-1])) / 5
    reached = next((rows[i]["step"] for i in range(2,len(rows)) if min(curve[i-2:i+1]) >= .8), None)
    return dict(auc=area, end=curve[-1], b5=series[-1][-1], worst=min(series[-1]), forget=drop,
                peak_drop=max(curve)-curve[-1], reached=reached,
                restricted_steps=reached if reached is not None else rows[-1]["step"])


def practice_metrics(practice, pools, held, csv_tables, key):
    starts = [[0]*5 for _ in range(20)]
    done = [r for r in practice if r[3]]
    ticks = 0
    overlap = set()
    for bucket, index, commands, _ in practice:
        starts[ticks // 2000][bucket] += 1
        ticks += len(commands)
        h, v, f = pools["train"][bucket][index]
        for i, char in enumerate(commands):
            if i and (h, v, f) in held:
                overlap.add((h, v, f))
            a = int(char)
            v, f = v + a - 1, f - a
            h += v
    check(ticks == 40000, f"{key} budget")
    for i, counts in enumerate(starts):
        csv_tables.compare("sampling", (*key, i*2000),
                           dict(to_exclusive=(i+1)*2000, **bucket_fields(counts)))
    return dict(train_success=sum(r[3]=="soft" for r in done)/len(done),
                length=mean(len(r[2]) for r in done), episodes=len(done),
                censored=len(practice)-len(done), overlap=len(overlap))


def check_bound_study(block, timer, csv_tables, areas):
    d = run_path(block["number"])
    meta, cfg = load_manifest(d)
    lock = read_lock(d, meta)
    check(lock_material(d, ROOT, timer) == lock["material"], "study inputs differ from the lock")
    completed = complete_scores(d, meta, lock)
    check(datetime.fromisoformat(lock["locked_at"]) <= datetime.fromisoformat(completed["completed_at"]), "timestamps")
    check(block["lock"] == lock["digest"] and block["identity"] == meta["identity"], "summary lock")
    check(hash_file(ROOT/"docs/protocol.md") == lock["material"]["protocol"], "protocol has changed")
    pools = {key:load_pool(d,meta,key) for key in ("train","dev","sealed","shift")}
    held = {s for group in pools["sealed"] for s in group}
    flattened = [s for groups in pools.values() for g in groups for s in g]
    check(len(flattened) == len(set(flattened)) == 2197, "launch overlap")
    check(cfg["steps"] == 40000 and cfg["target"] == {"rate":.8, "consecutive":3}, "registered goal")
    check(block["config"] == cfg and len(set(cfg["seeds"])) == 16, "seed set")
    endpoint_count = students = 0
    for method in cfg["methods"]:
        computed = []
        for seed in cfg["seeds"]:
            timer.between()
            key = f"base-{method}-{seed}"
            identity = (block["number"], method, seed)
            archive = read_score(d,key,lock)
            curve = archive["curve"]
            check([r["step"] for r in curve] == list(range(0,40001,2000)), key+" clock")
            vals = recompute(curve, meta["counts"]["sealed"], csv_tables, identity, areas)
            vals["shift"] = mean(balanced(archive["shift"], meta["counts"]["shift"]))
            for b, group in enumerate(pools["sealed"]):
                last = curve[-1]
                for state, seq, bit in zip(group, last["traces"][b], last["bits"][b], strict=True):
                    trace(state,seq,bit)
                    endpoint_count += 1
            raw, dev, receipt = paths(d,key)
            practice = read_json(raw)["records"]
            vals.update(practice_metrics(practice, pools, held, csv_tables, identity))
            stamp = read_json(receipt)
            vals.update(teacher_s=stamp["teacher_s"], training_s=stamp["training_s"],
                        extra_steps=stamp["probe_steps"])
            students += 1
            dev_stats = recompute(read_json(dev),meta["counts"]["dev"])
            vals["dev_end"], vals["dev_auc"] = dev_stats["end"], dev_stats["auc"]
            row = next(r for r in block["rows"][method] if r["seed"]==seed)
            csv_tables.compare("seeds", identity, vals)
            for stat, expected in vals.items():
                equal(row[stat],expected,key+"/"+stat)
            computed.append(vals)
            if "shock" in cfg["variants"]:
                shock = read_score(d,f"shock-{method}-{seed}",lock)["curve"]
                check(shock[0]["bits"] == curve[10]["bits"], "pre-block mismatch")
                rates = [(r["step"]-shock[1]["step"],balanced(r,meta["counts"]["sealed"])[0]) for r in shock[:-1]]
                pre = rates[0][1]
                match = next((rates[i][0] for i in range(2,len(rates))
                              if min(rates[i-1][1],rates[i][1])>=pre), None)
                rec = next(r for r in block["shock_rows"][method] if r["seed"] == seed)
                check([x for x,_ in rates[1:]] == list(range(0,6001,500)), "recovery grid")
                expected = dict(pre=pre, post=rates[1][1], drop=pre-rates[1][1], recovery=match,
                                restricted_recovery=match if match is not None else 6000,
                                block_steps=-rates[0][0], easy_end=rates[-1][1],
                                loss_area=integral([max(0, pre-v) for _,v in rates[1:]]))
                csv_tables.compare("intervention", identity, expected)
                for stat,value in expected.items():
                    equal(rec[stat],value,stat+" intervention")
                for offset,value in rates[1:]:
                    csv_tables.compare("recovery", (*identity,offset), dict(B1=value))
        for stat in set(computed[0]) - {"reached", "extra_steps", "censored"}:
            series = [r[stat] for r in computed]
            agg = block["table"][method][stat]
            equal(agg["mean"],mean(series),method+"/"+stat)
            equal(agg["sd"],stdev(series),method+"/"+stat+" SD")
    return students, endpoint_count


def check_areas(effects, scope, label, sides, seeds, diffs, areas, csv_tables):
    # Bucket integrals above were evaluated directly from the saved success bits.
    series, influence = [], []
    for i, (seed, row) in enumerate(zip(seeds, effects["rows"], strict=True)):
        check(row["seed"] == seed, "incorrect seed order")
        left, right = (areas[(*side, seed)] for side in sides)
        buckets = [a-b for a,b in zip(left, right, strict=True)]
        remaining = mean(val for j,val in enumerate(diffs) if j != i)
        equal(mean(buckets), diffs[i], "macro area from bucket differences")
        equal(row["auc"], diffs[i], "area difference")
        equal(row["without"], remaining, "omitted seed")
        for a,b in zip(buckets,row["buckets"],strict=True):
            equal(a,b,"bucket area")
        values = dict(auc=diffs[i], mean_without_seed=remaining, **bucket_fields(buckets))
        csv_tables.compare("paired_areas", (scope, label, seed), values)
        series.append(buckets)
        influence.append(remaining)
    equal(effects["low"],min(influence),"lower influence bound")
    equal(effects["high"],max(influence),"upper influence bound")
    equal(effects["median"],median(diffs),"median difference")
    for estimate, group in zip(effects["buckets"],zip(*series),strict=True):
        equal(estimate,mean(group),"average bucket area")


def check_intervals(result, timer, areas, csv_tables):
    # Reconstruct the registered index stream via uniform variates, independent of the report code.
    raw_seed = sha256(b'[71237,"paired-bootstrap"]').hexdigest()
    rng = Random(int(raw_seed,16))
    samples = [[int(16*rng.random()) for _ in range(16)] for _ in range(5000)]
    count = 0
    main, alternate = result["main"], result["alternate"]
    for block, contrasts in ((main,main["comparisons"]), (alternate,alternate["comparisons"]),
                             (None,result["sensitivity"])):
        for label, metrics in contrasts.items():
            timer.between()
            if block:
                a, b = label.split("-")
                left, right = block["rows"][a], block["rows"][b]
                scope = block["number"]
                sides = ((scope,a),(scope,b))
            else:
                left, right = alternate["rows"][label], main["rows"][label]
                scope = "sensitivity"
                sides = ((alternate["number"],label),(main["number"],label))
            for metric, expected in metrics.items():
                x = {r["seed"]:r[metric] for r in left}
                y = {r["seed"]:r[metric] for r in right}
                check(sorted(x) == sorted(y) == expected["seeds"], "lost pair")
                differences = [x[s]-y[s] for s in sorted(x)]
                ordered = sorted(sum(differences[i] for i in indices)/16 for indices in samples)
                stats = dict(mean=mean(differences), low=ordered[125], high=ordered[4875],
                             sd=stdev(differences), n=len(differences),
                             wins=sum(v>0 for v in differences), ties=differences.count(0))
                csv_tables.compare("paired", (scope,label,metric), stats)
                for name, value in stats.items():
                    equal(expected[name],value,label+" "+name)
                if metric == "auc":
                    check_areas(result["breakdown"][scope][label], scope, label, sides,
                                sorted(x), differences, areas, csv_tables)
                count += 1
    return count


def links():
    count = 0
    for path in [ROOT/"README.md",ROOT/"README.zh-CN.md",ROOT/"CHANGELOG.md",
                 *(ROOT/"docs").glob("*.md"),ROOT/"MORNING.md"]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", text):
            location = target.split("?",1)[0].split("#",1)[0]
            if not location:
                continue
            dest = (path.parent / location).resolve()
            check(not Path(location).is_absolute() and dest.is_relative_to(ROOT) and dest.exists(),
                  str(path.name)+" broken local reference: "+target)
            count += 1
    return count


def validate_artifacts(minutes):
    timer = Budget(minutes,allow_acceptance=True)
    timer.between()
    n = 0
    with exclusive():
        for i in range(2,13):
            folder=run_path(f"{i:03}")
            meta,_=load_manifest(folder)
            for key in meta["jobs"]:
                timer.between()
                stamp = receipt_for(folder,meta,key)
                check(stamp and stamp["seconds"]<180 and stamp["probe_steps"]==0,key+" resource or receipt")
                n+=1
        print("Verified receipt and raw file hashes for",n,"training batches.")
        result=read_json(ROOT/"report/summary.json")
        csv_tables, areas = PublishedTables(), {}
        totals = [check_bound_study(result[k], timer, csv_tables, areas) for k in ("main","alternate")]
        students, flights = [sum(col) for col in zip(*totals)]
        check((students,flights)==(224,79520),"endpoint archive size")
        print("Verified", flights, "held-out endpoint traces from", students, "regular students.")
        count = check_intervals(result, timer, areas, csv_tables)
        print("Verified", count, "paired intervals, bucket area differences and recovery criteria.")
        csv_tables.finish()
        sync()
        print("Checked",links(),"relative documentation links.")
        print("Peak working set",round((working_set_peak() or 0)/1048576,1),"MiB")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=3)
    try:
        validate_artifacts(parser.parse_args().minutes)
    except Pause as exc:
        print("Paused.", exc)
        sys.exit(1)
