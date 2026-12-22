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
from statistics import mean, stdev
import sys

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.batches import load_manifest, load_pool, paths, receipt_for, run_path
from autocurriculum.codec import ROOT, hash_file, read_json
from autocurriculum.runtime import Budget, exclusive, Pause, working_set_peak
from autocurriculum.sealed import read_lock, read_score, complete_scores
from tools.sync_readmes import sync


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def equal(x, y, label):
    if x is None or y is None:
        check(x is y, label)
    elif not math.isclose(x, y, abs_tol=2e-12, rel_tol=1e-12):
        raise ValueError(f"{label} {x} != {y}")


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


def recompute(rows, counts):
    series = [balanced(r, counts) for r in rows]
    curve = [sum(v) / 5 for v in series]
    # Equal spacing was fixed before training. Integrate with endpoint half weights.
    area = (sum(curve[1:-1]) + (curve[0] + curve[-1])/2) / (len(curve)-1)
    peaks = [max(col) for col in zip(*series)]
    drop = sum(a-b for a,b in zip(peaks, series[-1])) / 5
    reached = next((rows[i]["step"] for i in range(2,len(rows)) if min(curve[i-2:i+1]) >= .8), None)
    return dict(auc=area, end=curve[-1], b5=series[-1][-1], worst=min(series[-1]), forget=drop,
                peak_drop=max(curve)-curve[-1], reached=reached,
                restricted_steps=reached if reached is not None else rows[-1]["step"])


def check_bound_study(block, timer, csv_rows):
    d = run_path(block["number"])
    meta, cfg = load_manifest(d)
    lock = read_lock(d, meta)
    completed = complete_scores(d, meta, lock)
    check(datetime.fromisoformat(lock["locked_at"]) <= datetime.fromisoformat(completed["completed_at"]), "timestamps")
    check(block["lock"] == lock["digest"] and block["identity"] == meta["identity"], "summary lock")
    check(hash_file(ROOT/"docs/protocol.md") == lock["material"]["protocol"], "protocol has changed")
    pools = {key:load_pool(d,meta,key) for key in ("train","dev","sealed","shift")}
    flattened = [s for groups in pools.values() for g in groups for s in g]
    check(len(flattened) == len(set(flattened)) == 2197, "launch overlap")
    check(cfg["steps"] == 40000 and cfg["target"] == {"rate":.8, "consecutive":3}, "registered goal")
    check(block["config"] == cfg and len(set(cfg["seeds"])) == 16, "seed set")
    endpoint_count = steps = 0
    for method in cfg["methods"]:
        computed = []
        for seed in cfg["seeds"]:
            timer.between()
            key = f"base-{method}-{seed}"
            archive = read_score(d,key,lock)
            curve = archive["curve"]
            check([r["step"] for r in curve] == list(range(0,40001,2000)), key+" clock")
            vals = recompute(curve,meta["counts"]["sealed"])
            vals["shift"] = mean(balanced(archive["shift"], meta["counts"]["shift"]))
            for b, group in enumerate(pools["sealed"]):
                last = curve[-1]
                for state, seq, bit in zip(group, last["traces"][b], last["bits"][b], strict=True):
                    trace(state,seq,bit)
                    endpoint_count += 1
            raw, dev, _ = paths(d,key)
            practice = read_json(raw)["records"]
            done = [r for r in practice if r[3]]
            ticks = sum(len(r[2]) for r in practice)
            check(ticks == 40000, key+" budget")
            steps += ticks
            vals["train_success"] = sum(r[3]=="soft" for r in done)/len(done)
            vals["length"] = mean(len(r[2]) for r in done)
            dev_stats = recompute(read_json(dev),meta["counts"]["dev"])
            vals["dev_end"], vals["dev_auc"] = dev_stats["end"], dev_stats["auc"]
            row = next(r for r in block["rows"][method] if r["seed"]==seed)
            csvrow = csv_rows[block["number"],method,seed]
            for stat, expected in vals.items():
                equal(row[stat],expected,key+"/"+stat)
                equal(float(csvrow[stat]) if csvrow[stat] else None,expected,"CSV "+key+"/"+stat)
            computed.append(vals)
            if "shock" in cfg["variants"]:
                shock = read_score(d,f"shock-{method}-{seed}",lock)["curve"]
                check(shock[0]["bits"] == curve[10]["bits"], "pre-block mismatch")
                rates = [(r["step"]-shock[1]["step"],balanced(r,meta["counts"]["sealed"])[0]) for r in shock[:-1]]
                pre = rates[0][1]
                match = next((rates[i][0] for i in range(2,len(rates))
                              if min(rates[i-1][1],rates[i][1])>=pre), None)
                rec = next(r for r in block["shock_rows"][method] if r["seed"] == seed)
                equal(rec["drop"],pre-rates[1][1],"B1 drop")
                equal(rec["recovery"],match,"confirmation")
                equal(rec["restricted_recovery"],match if match is not None else 6000,"censoring")
                check([x for x,_ in rates[1:]] == list(range(0,6001,500)), "recovery grid")
        for stat in set(computed[0]) - {"reached"}:
            series = [r[stat] for r in computed]
            agg = block["table"][method][stat]
            equal(agg["mean"],mean(series),method+"/"+stat)
            equal(agg["sd"],stdev(series),method+"/"+stat+" SD")
    return steps, endpoint_count


def check_intervals(result, timer):
    # Reconstruct the registered index stream via uniform variates, independent of the report code.
    raw_seed = sha256(b'[71237,"paired-bootstrap"]').hexdigest()
    rng = Random(int(raw_seed,16))
    samples = [[int(16*rng.random()) for _ in range(16)] for _ in range(5000)]
    count = 0
    main, alternate = result["main"], result["alternate"]
    for block, contrasts in ((main,main["comparisons"]), (alternate,alternate["comparisons"]),
                             (None,result["sensitivity"])):
        for label, metrics in contrasts.items():
            timer.check()
            if block:
                a, b = label.split("-")
                left, right = block["rows"][a], block["rows"][b]
            else:
                left, right = alternate["rows"][label], main["rows"][label]
            for metric, expected in metrics.items():
                x = {r["seed"]:r[metric] for r in left}
                y = {r["seed"]:r[metric] for r in right}
                check(sorted(x) == sorted(y) == expected["seeds"], "lost pair")
                differences = [x[s]-y[s] for s in sorted(x)]
                ordered = sorted(sum(differences[i] for i in indices)/16 for indices in samples)
                equal(expected["mean"],mean(differences),label+" mean")
                equal(expected["low"],ordered[125],label+" lower")
                equal(expected["high"],ordered[4875],label+" upper")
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
            meta,cfg=load_manifest(folder)
            for key in meta["jobs"]:
                timer.check()
                stamp = receipt_for(folder,meta,key)
                check(stamp and stamp["seconds"]<180 and stamp["probe_steps"]==0,key+" resource or receipt")
                n+=1
        print("Verified receipt and raw file hashes for",n,"training batches.")
        result=read_json(ROOT/"report/summary.json")
        with (ROOT/"report/seeds.csv").open(encoding="utf-8-sig",newline="") as fp:
            rows=list(csv.DictReader(fp))
        index={(r["run"],r["method"],int(r["seed"])):r for r in rows}
        check(len(rows)==len(index)==224,"per-student table")
        totals=[check_bound_study(result[k],timer,index) for k in ("main","alternate")]
        print("Verified",sum(r[1] for r in totals),"recorded held-out endpoint traces and",len(rows),"CSV rows.")
        print("Verified",check_intervals(result,timer),"paired intervals and the two recovery checks.")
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
