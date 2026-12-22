"""Independent fit, random draw, cost, interval and evidence checks for 042.

Read only saved training and score records. The verifier does not import
the matched study's teacher, registration, analysis, decoder for Q, or runner.
"""
import os
for variable in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

import argparse
from collections import Counter, deque
from math import exp, lcm
from pathlib import Path
from random import Random
from statistics import mean
import sys
from time import monotonic

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from autocurriculum.codec import ROOT, fingerprint, hash_file, read_json
from autocurriculum.runtime import Budget, Pause, exclusive, working_set_peak
from tools.check_split_misses import expense
from tools.verify_multisplit import (DEN, EVAL, TICKS, TRAIN, Tables, check_effects, check_means,
                                    counts, endpoint, equals, outcome, read_class, require, same, training)


BASE = ROOT/"runs/042"
LABELS = [f"M{i:02d}" for i in range(1,17)]
METHODS = ["adaptive","matched","uniform"]


def roster(cfg,meta):
    numbers = Random(20261223042).sample(range(11000000,90000000),96)
    expected = {s:numbers[16+i*5:21+i*5] for i,s in enumerate(LABELS)}
    jobs = [f"{s}-{seed}-{m}" for s in LABELS for seed in expected[s] for m in METHODS]
    require(meta["jobs"]==jobs and cfg["splits"]==expected and cfg["order"]==METHODS,"roster")
    require(meta["protocol"]==hash_file(ROOT/"docs/matched-protocol.md"),"protocol")
    require(cfg["plan"]==read_json(ROOT/"configs/matched.json"),"registered constants")
    require(cfg["methods"]["adaptive"]==read_json(ROOT/"configs/design/031.json")["recipe"],"031 changed")
    require(cfg["student"]==read_json(ROOT/"configs/multisplit.json")["student"],"student changed")
    population = None
    for j,s in enumerate(LABELS):
        part = meta["inputs"][s]
        require(part["seed"]==numbers[j],"wrong split seed")
        rng = Random(numbers[j])
        pools = []
        for role,sizes in (("train",TRAIN),("dev",EVAL),("sealed",EVAL)):
            path = BASE/"inputs"/s/(role+".json")
            require(hash_file(path)==part["files"][role],"assignment digest")
            buckets = read_json(path)
            require(tuple(map(len,buckets))==sizes,"stratification")
            pools.append(buckets)
        starts = [tuple(x) for pool in pools for bucket in pool for x in bucket]
        require(len(set(starts))==len(starts)==1782,"non-disjoint split")
        if population is None:
            population = [sorted(x for row in group for x in row) for group in zip(*pools,strict=True)]
        for b,g in enumerate(population):
            order = g.copy()
            rng.shuffle(order)
            n = EVAL[b]
            require([p[b] for p in pools]==[sorted(order[2*n:]),sorted(order[n:2*n]),sorted(order[:n])],
                    "unreproducible pool")
    require(meta["shift"]==hash_file(BASE/"inputs/shift.json"),"different higher starts")
    return expected


def fit(timer,cfg,meta):
    folder = ROOT/"runs/031"
    jobs = read_json(folder/"manifest.json")
    fixed = cfg["methods"]["matched"]
    require(fixed["family"]=="profile" and fixed["stride"]==2000,"profile clock")
    require(meta["fit"]["source"]==jobs["identity"] and meta["fit"]["historical_steps"]==960000,
            "fit sources")
    expected = [key for key in jobs["jobs"] if key.endswith("-a031")]
    require(set(expected)==set(meta["fit"]["batches"]) and len(expected)==24,"profile sample size")
    rates = []
    for key in expected:
        timer.between()
        data,stamp = read_class(folder,jobs,key)
        require(meta["fit"]["batches"][key]==stamp["hash"],"training input changed")
        _,windows,_,_ = training(data["raw"])
        rates.append([[n/sum(row) for n in row] for row in windows[1:]])
    p = [[mean(group[t][b] for group in rates) for b in range(5)] for t in range(20)]
    for a,ref in zip(p,fixed["probabilities"],strict=True):
        for x,v in zip(a,ref,strict=True):
            same(x,v,"historical draw frequency")
    print("All new assignments and 100 fitted probabilities agree with the registered D logs.",flush=True)
    return p


def check_draws(raw,profile):
    rng = Random(int(fingerprint([int(raw["seed"]),"teacher"]),16))
    method = raw["method"]
    history = [deque(maxlen=64) for _ in range(5)]
    clock = 0
    last = None
    n = 0
    for b,i,text,result in raw["records"]:
        if method=="matched":
            p = profile[clock//2000]
        elif method=="uniform":
            p = [.2]*5
        else:
            estimates = [(sum(w)+8)/(len(w)+16) for w in history]
            weights = [exp(8*(.5-x)) for x in estimates]
            if clock>=8000:
                weights[-1] *= 1.5
            p = [.02+.9*x/sum(weights) for x in weights]
        u = rng.random()
        chosen = next((j for j in range(5) if u<sum(p[:j+1])),4)
        require(chosen==b,"teacher choice inconsistent with training history")
        last = clock,b,i,p[b]
        tick = clock+len(text)
        if tick//2000>clock//2000:
            record = raw["decisions"][tick//2000]
            require(record[:3]==list(last[:3]),"wrong checkpoint lesson")
            same(record[4],last[3],"wrong draw probability")
        if result:
            history[b].append(result=="soft")
        clock = tick
        n += 1
    require(clock==40000,"interaction count")
    return n


def ledger(timer,tables,meta,profile,plans,stats):
    audit = read_json(BASE/"audit.json")
    lock = read_json(BASE/"lock.json")
    scores = read_json(BASE/"scores.json")
    require(lock["digest"]==fingerprint(lock["input"]),"lock integrity")
    require(lock["input"]["identity"]==audit["identity"]==meta["identity"]==stats["hashes"]["identity"],
            "study identity")
    require(scores["lock"]==hash_file(BASE/"lock.json")==stats["hashes"]["lock"],"score lock")
    require(hash_file(BASE/"scores.json")==stats["hashes"]["scores"],"score file list")
    for k,sha in lock["input"]["hashes"].items():
        require(hash_file(BASE/(k+".json"))==sha,"modified lock input")
    require(set(scores["files"])==set(meta["jobs"])==set(audit["files"]),"incomplete evidence")
    require(audit["total_steps"]==9600000 and audit["frames"]==5040 and audit["extra_steps"]==0,"audit totals")
    alt = read_json(BASE/"inputs/shift.json")
    require(sum(map(len,alt))==415,"shift set")
    scale = lcm(*map(len,alt))
    n = lessons = 0
    samples = {m:{} for m in METHODS}
    missed = Counter()
    for s in LABELS:
        held = read_json(BASE/"inputs"/s/"sealed.json")
        for seed in plans[s]:
            for m in METHODS:
                timer.between()
                key = f"{s}-{seed}-{m}"
                info,stamp = read_class(BASE,meta,key)
                raw = info["raw"]
                require(raw["encoding"]=="partial" and not info["full"] and
                        len(info["q_hashes"])==21,"unexpected snapshot encoding")
                cert = BASE/"checks"/(key+".json")
                body = read_json(cert)
                require(hash_file(cert)==audit["files"][key] and body["digest"]==fingerprint(body["proof"]) and
                        body["input"]["raw"]==stamp["hash"] and body["input"]["receipt"]==
                        hash_file(BASE/"receipts"/(key+".json")),"proof evidence")
                require(body["proof"]["steps"]==40000 and body["proof"]["frames"]==21,"incomplete proof")
                lessons += check_draws(raw,profile)
                path = BASE/"sealed"/(key+".json.gz")
                item = read_json(path)
                require(hash_file(path)==scores["files"][key] and item["digest"]==fingerprint(item["data"])
                        and item["lock"]==scores["lock"] and item["key"]==key,"invalid score payload")
                data = item["data"]
                curve = data["curve"]
                endpoint(curve[-1],held)
                endpoint(data["shift"],alt)
                ranks = [(0,53),(2,35),*((4,j) for j in (0,6,13,20,27,34))]
                for frame,commands in zip(curve,data["examples"],strict=True):
                    for (b,index),text in zip(ranks,commands,strict=True):
                        require(outcome(held[b][index],text)==frame["bits"][b][index],"saved illustration")
                missed[m] += sum(bits.count("0") for bits in curve[-1]["bits"])
                metrics,units,wins,macro,drop,_,final = counts(curve)
                practice,windows,draws,success = training(raw)
                costs = expense(raw)
                z = data["shift"]["bits"]
                shift = [bits.count("1")/len(bits) for bits in z]
                units.update(shift=sum(bits.count("1")*(scale//len(bits)) for bits in z),
                             restricted_steps=metrics["restricted_steps"])
                row = dict(metrics,**practice,shift=mean(shift),teacher_s=stamp["teacher_s"],
                           training_s=stamp["training_s"],extra_steps=0)
                for b in range(5):
                    col = "B"+str(b+1)
                    row["end_"+col] = final[b]
                    row["shift_"+col] = shift[b]
                    row["draws_"+col] = draws[b]
                    row["wins_"+col] = success[b]
                    row["steps_"+col] = sum(y[b] for y in costs)
                tables.check("students",(m,s,seed),row)
                for j,t in enumerate(TICKS):
                    fields = dict(macro=macro[j],forget=drop[j])
                    for b in range(5):
                        col = "B"+str(b+1)
                        fields[col] = wins[j][b]/EVAL[b]
                        fields["interval_draws_"+col] = windows[j][b]
                        fields["interval_steps_"+col] = costs[j][b]
                    tables.check("checkpoints",(m,s,seed,t),fields)
                samples[m][s,seed] = dict(row,units=units,curve=macro,fail_curve=drop,bucket_hits=wins,
                                          intervals=windows,costs=costs)
                n += 1
        if n%60==0:
            print(f"Verified {n}/240 jobs, {lessons:,} teacher draws and corresponding stored outcomes.",flush=True)
    require(missed==stats["missed"] and lessons==audit["lessons"],"flight counts")
    return samples


def matching(tables,stats,profile):
    g = stats["table"]
    c = stats["interaction_shares"]
    values = []
    for j,p in enumerate(profile):
        # Summing positive differences equals half the L1 distance on the simplex.
        tv = sum(max(0,x-y) for x,y in zip(g["adaptive"]["heat"][j],g["matched"]["heat"][j],strict=True))
        values.append(tv)
        same(tv,stats["balance"]["window_tv"][j],"exposure distance")
        for b in range(5):
            expected = dict(stop=(j+1)*2000,fitted_draw_probability=p[b],window_tv=tv)
            for m in METHODS:
                expected[m+"_start_share"] = g[m]["heat"][j][b]
                expected[m+"_step_share"] = c[m]["heat"][j][b]
            tables.check("exposure",(2000*j,"B"+str(b+1)),expected)
    gap = abs(g["adaptive"]["share"][4]-g["matched"]["share"][4])
    costs = abs(c["adaptive"]["share"][4]-c["matched"]["share"][4])
    equals(stats["balance"],dict(mean_tv=mean(values),b5_gap=gap,b5_step_gap=costs,
                                 adequate=mean(values)<=.04 and gap<=.02),"match criteria")
    verdicts = [stats["comparisons"]["adaptive-matched"][k]["verdict"] for k in ("auc","end")]
    joint = verdicts[0] if verdicts[0]==verdicts[1] else "unresolved"
    require(joint==stats["primary_verdict"],"joint mechanism decision")


def verify(minutes,start):
    timer = Budget(minutes,ROOT,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(ROOT):
        cfg = read_json(BASE/"config.json")
        meta = read_json(BASE/"manifest.json")
        data = read_json(ROOT/"report/matched.json")
        require(meta["identity"]==fingerprint({k:v for k,v in meta.items() if k!="identity"}),"identity")
        require(fingerprint(cfg)==meta["config"] and cfg==data["config"] and data["fit"]==960000,"configuration")
        plans = roster(cfg,meta)
        fitted = fit(timer,cfg,meta)
        tables = Tables(data,matched=True)
        samples = ledger(timer,tables,meta,fitted,plans,data)
        check_means(samples,plans,tables,data,splits=LABELS)
        check_effects(timer,samples,plans,tables,data,matched=True)
        matching(tables,data,fitted)
        print(f"Verified all {tables.finish():,} matched-study CSV rows, costs, profile agreement and joint decision. "
              f"Peak {(working_set_peak() or 0)/2**20:.1f} MiB.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=15)
    try:
        print("Python",sys.executable,"| stored synthetic data, offline | CPU threads=1",flush=True)
        verify(parser.parse_args().minutes,monotonic())
    except Pause as exc:
        print("Paused.",exc)
        sys.exit(1)
