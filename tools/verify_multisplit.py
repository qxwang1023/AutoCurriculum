"""Cross-check the published partition study using only saved records and counts.

This checker does not import the reporting, student, ranking or inference code.
It never asks a policy to fly. The only shared binary primitive is the decoder.
"""
import os
for variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

import argparse
from base64 import b64decode
from collections import Counter
import csv
import json
from math import isclose, lcm, fsum
from pathlib import Path
from random import Random
from statistics import mean, stdev
import sys
import zlib
from time import monotonic

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from autocurriculum.codec import ROOT, fingerprint, hash_file, read_json
from autocurriculum.multi.storage import decode
from autocurriculum.runtime import Budget, Pause, exclusive, working_set_peak
from tools.check_split_misses import Census, PEER, expense
from tools.check_origins import OriginAudit

RUNS = ROOT/"runs"
REPORT = ROOT/"report"
SEALED = RUNS/"041"
PARTITIONS = RUNS/"013"
SPLITS = [f"S{i:02d}" for i in range(1,17)]
TRAIN = (322,267,214,161,108)
EVAL = (107,89,71,53,35)
DEN = lcm(*EVAL)
SEEDS = 8
TICKS = list(range(0,40001,2000))


def require(test,message):
    if not test:
        raise ValueError(message)


def same(value,target,why):
    if target is None:
        require(value in (None,""),why)
    elif isinstance(target,(int,float)):
        require(isclose(float(value),target,rel_tol=2e-12,abs_tol=2e-13),f"{why}: {value} differs from {target}")
    else:
        require(value==target,why)


def equals(row,expected,location):
    for key,value in expected.items():
        same(row[key],value,location+" "+key)


class Tables:
    def __init__(self,summary,*,matched=False):
        keys = {"design":"phase method","means":"method split","students":"method split seed",
                "checkpoints":"method split seed step","effects":"contrast metric","buckets":"contrast metric bucket",
                "misses":"method split seed bucket held_index"}
        prefix = "matched_" if matched else "split_"
        if matched:
            del keys["design"],keys["misses"]
            keys["exposure"] = "start bucket"
        else:
            keys["origins"] = "height speed fuel"
        self.views = {}
        self.count = 0
        require(set(summary["exports"])=={prefix+k+".csv" for k in keys},"published CSV roster")
        for title,columns in keys.items():
            path = REPORT/(prefix+title+".csv")
            require(hash_file(path)==summary["exports"][path.name],"published CSV changed")
            rows = self.views[title] = {}
            with path.open(encoding="utf-8",newline="") as stream:
                for row in csv.DictReader(stream):
                    key = tuple(row[col] for col in columns.split())
                    require(key not in rows,"duplicate key in "+title)
                    rows[key] = row

    def check(self,title,key,expected):
        actual = self.views[title].pop(tuple(map(str,key)))
        equals(actual,expected,title+" "+" ".join(map(str,key)))
        self.count += 1

    def finish(self):
        require(not any(self.views.values()),"unexpected extra rows")
        return self.count


def assignment_check(timer):
    cfg = read_json(ROOT/"configs/multisplit.json")
    index = read_json(PARTITIONS/"manifest.json")
    require(fingerprint({k:v for k,v in index.items() if k!="identity"})==index["identity"],"assignment identity")
    require(read_json(PARTITIONS/"config.json")==cfg,"assignment plan")
    require(hash_file(ROOT/"docs/multisplit-protocol.md")==index["protocol"],"registered protocol")
    numbers = Random(cfg["generator"]).sample(range(1000000,10000000),200)
    labels = [f"{prefix}{i:02d}" for prefix,n in (("D",4),("V",4),("S",16)) for i in range(1,n+1)]
    require(set(index["splits"])==set(labels),"unregistered split")
    base = 24
    population = None
    all_seeds = {}
    for j,label in enumerate(labels):
        timer.between()
        entry = index["splits"][label]
        count = 8 if label.startswith("S") else 6
        require(entry["split_seed"]==numbers[j] and entry["seeds"]==numbers[base:base+count],"seed assignment")
        all_seeds[label] = entry["seeds"]
        base += count
        pools = []
        for name,sizes in (("train",TRAIN),("dev",EVAL),("sealed",EVAL)):
            path = PARTITIONS/"inputs"/label/(name+".json")
            require(hash_file(path)==entry["files"][name],"input hash")
            rows = read_json(path)
            require(tuple(map(len,rows))==sizes,"wrong strata")
            pools.append(rows)
        tasks = [tuple(x) for bundle in pools for bucket in bundle for x in bucket]
        require(len(set(tasks))==len(tasks)==1782,"overlapping starting triples")
        if population is None:
            population = [sorted(x for group in groups for x in group) for groups in zip(*pools)]
        rng = Random(entry["split_seed"])
        for b,group in enumerate(population):
            shuffled = group.copy()
            rng.shuffle(shuffled)
            k = EVAL[b]
            expected = [sorted(shuffled[2*k:]),sorted(shuffled[k:2*k]),sorted(shuffled[:k])]
            require([pool[b] for pool in pools]==expected,"a random assignment differs")
    require(hash_file(PARTITIONS/"inputs/shift.json")==index["shift"],"shift hash")
    require(base==200,"missing paired seeds")
    print("24 assignments, 176 distinct student seeds and all partition lists agree.",flush=True)
    return all_seeds


def counts(frames):
    require([r["step"] for r in frames]==TICKS,"checkpoint times")
    wins = []
    total = []
    for frame in frames:
        row = frame["bits"]
        require(tuple(map(len,row))==EVAL and not set("".join(row)).difference("01"),"invalid bits")
        c = [s.count("1") for s in row]
        wins.append(c)
        total.append(sum(x*(DEN//n) for x,n in zip(c,EVAL)))
    def trapezoid(y):
        return 2*sum(y)-y[0]-y[-1]
    area_units = [trapezoid(y) for y in zip(*wins)]
    bucket_auc = [v/(40*n) for v,n in zip(area_units,EVAL)]
    final = [x/n for x,n in zip(wins[-1],EVAL)]
    macro = [v/(5*DEN) for v in total]
    hit = next((TICKS[i] for i in range(2,21) if min(total[i-2:i+1])>=4*DEN),None)
    drop = [sum((max(col)-col[-1])*(DEN//n) for col,n in zip(zip(*wins[:i+1]),EVAL))/(5*DEN)
            for i in range(len(wins))]
    metrics = dict(auc=trapezoid(total)/(200*DEN),end=macro[-1],b5=final[4],worst=min(final),
                   forget=drop[-1],peak_drop=max(macro)-macro[-1],reached=hit,restricted_steps=hit or 40000)
    exact = dict(auc=trapezoid(total),end=total[-1],bucket_auc=area_units,bucket_end=wins[-1])
    exact.update(b5=wins[-1][-1],worst=min(v*(DEN//n) for v,n in zip(wins[-1],EVAL)))
    exact["forget"]=fsum(max(values)/n-values[-1]/n for values,n in zip(zip(*wins),EVAL))/5
    return metrics, exact, wins, macro, drop, bucket_auc, final


def training(raw):
    tick = 0
    intervals = [[0]*5 for _ in range(21)]
    count = total = ok = missing = 0
    success = [0]*5
    for b,i,s,outcome in raw["records"]:
        require(i<TRAIN[b] and not missing,"invalid classroom index or early censoring")
        intervals[tick//2000+1][b] += 1
        tick += len(s)
        if outcome:
            count += 1
            total += len(s)
            success[b] += int(outcome=="soft")
            ok += int(outcome=="soft")
        else:
            missing += 1
    require(tick==40000,"interaction budget")
    draws = [sum(v) for v in zip(*intervals)]
    metrics = dict(steps=tick,episodes=count,train_success=ok/count,length=total/count,censored=missing)
    return metrics,intervals,draws,success


def read_class(folder,meta,key):
    path = folder/"batches"/(key+".bin.gz")
    receipt = read_json(folder/"receipts"/(key+".json"))
    require(receipt["identity"]==meta["identity"] and receipt["key"]==key and
            receipt["steps"]==40000 and receipt["extra_steps"]==0 and hash_file(path)==receipt["hash"],
            "receipt integrity "+key)
    log = decode(path.read_bytes(),restore=folder==SEALED and key.split("-")[2] in PEER)
    row = log["raw"]
    require(row["method"]==key.split("-")[2] and row["seed"]==int(key.split("-")[1]),"method and seed")
    require(fingerprint(row["decisions"])==receipt["decisions"],"teacher log")
    return log,receipt


def development(timer,roster,tables,summary):
    allrows = {}
    designs = []
    for number in [*range(15,34),40]:
        group = "V" if number==40 else "D"
        folder = RUNS/f"{number:03d}"
        cfg = read_json(folder/"config.json")
        meta = read_json(folder/"manifest.json")
        doc = read_json(folder/"development.json")
        require(fingerprint(doc["rows"])==doc["digest"],"development evidence")
        if 16<=number<=33:
            trial = read_json(ROOT/"configs/design"/f"{number:03d}.json")
            require(cfg["trial"]==trial and trial["control"]=={**trial["recipe"],"feedback":False},"hypothesis or control")
            designs.append(trial)
        require(cfg["splits"]=={s:v for s,v in roster.items() if s[0]==group},"development roster")
        for name in cfg["order"]:
            students = []
            for s,seeds in cfg["splits"].items():
                for k in seeds:
                    timer.between()
                    key = f"{s}-{k}-{name}"
                    info,_ = read_class(folder,meta,key)
                    metrics,_,_,macro,_,auc,_ = counts(info["dev"])
                    practices,_,draws,_ = training(info["raw"])
                    prior = doc["rows"][name][len(students)]
                    equals(prior,dict(metrics,seed=k,split=s),key)
                    equals(prior,{x:practices[x] for x in ("train_success","length","episodes")},key)
                    require(prior["draws"]==draws,"design draws")
                    for x,y in zip(prior["macro"],macro,strict=True):
                        same(x,y,"development curve")
                    students.append(dict(metrics,draws=draws,area=auc,**practices))
            allrows[group,name] = students
            expected = {stat:mean(r[stat] for r in students) for stat in ["auc","end","b5","forget","train_success","length"]}
            expected["reached"] = sum(r["reached"] is not None for r in students)
            for i in range(5):
                expected["share_B"+str(i+1)] = mean(r["draws"][i]/sum(r["draws"]) for r in students)
                expected["area_B"+str(i+1)] = mean(r["area"][i] for r in students)
            tables.check("design",(group,name),expected)
        if number in (15,21,27,33,40):
            print(f"Recounted development evidence through run {number:03d}.",flush=True)

    def merit(group,name,ref="uniform"):
        a = allrows[group,name]
        b = allrows[group,ref]
        area,end = (mean(x[k]-y[k] for x,y in zip(a,b,strict=True)) for k in ("auc","end"))
        return min(area,end)+(area+end)/4
    ranking = sorted(((merit("D","a"+x["id"]),x["id"]) for x in designs),key=lambda p:(-p[0],p[1]))
    shortlist = read_json(RUNS/"040/decision.json")
    selection = read_json(SEALED/"decision.json")
    require(shortlist==summary["selection"] and selection==summary["choice"],"selection mismatch")
    for (score,key),item in zip(ranking,shortlist["ranking"],strict=True):
        equals(item,dict(id=key,score=score),"shortlist")
    ids = [k for _,k in ranking[:3]]
    require(ids==[i["id"] for i in shortlist["shortlist"]],"wrong shortlist")
    ranked = sorted(((merit("V","a"+k)+merit("V","a"+k,"c"+k)/4,k) for k in ids),key=lambda p:(-p[0],p[1]))
    for (score,key),item in zip(ranked,selection["ranking"],strict=True):
        equals(item,dict(id=key,score=score),"validation score")
    require(selection["winner"]["id"]==ranked[0][1],"wrong winner")
    print("Reproduced the shortlist and independent choice",ranked[0][1],flush=True)


def outcome(start,text):
    # At time t the vertical speed is v0 + total thrust - t.
    h,v,f = start
    burn = 0
    for t,a in enumerate(text,1):
        burn += int(a)
        require(a in "012" and burn<=f and t<=24,"illegal stored command")
        velocity = v+burn-t
        h += velocity
        if h<=0 or h>40 or t==24:
            require(t==len(text),"late command after a terminal event")
            return "1" if h<=0 and velocity>=-1 else "0"
    raise ValueError("truncated flight")


def endpoint(frame,starts):
    for items,bit,paths in zip(starts,frame["bits"],frame["traces"],strict=True):
        require("".join(outcome(s,t) for s,t in zip(items,paths,strict=True))==bit,"endpoint flight mismatch")


def score_archive(timer,roster,tables,data,replay):
    cfg = read_json(SEALED/"config.json")
    meta = read_json(SEALED/"manifest.json")
    scores = read_json(SEALED/"scores.json")
    lock = read_json(SEALED/"lock.json")
    audit = read_json(SEALED/"audit.json")
    spec = read_json(SEALED/"preflight.json")
    require(data["config"]==cfg and spec["analysis"]==data["analysis"],"wrong report plan")
    require(spec["identity"]==meta["identity"] and lock["digest"]==fingerprint(lock["input"]),"lock identity")
    require(hash_file(SEALED/"lock.json")==scores["lock"]==data["hashes"]["lock"],"wrong scoring lock")
    require(hash_file(SEALED/"scores.json")==data["hashes"]["scores"],"score index mismatch")
    require(audit["total_steps"]==35840000 and audit["frames"]==18816 and audit["extra_steps"]==0,
            "audit totals")
    for name,h in lock["input"]["hashes"].items():
        require(hash_file(SEALED/(name+".json"))==h,"locked "+name)
    expected = [f"{s}-{k}-{m}" for s in SPLITS for k in roster[s] for m in cfg["order"]]
    require(meta["jobs"]==expected and set(scores["files"])==set(expected)==set(audit["files"]),
            "incomplete student roster")
    alt = read_json(PARTITIONS/"inputs/shift.json")
    require(sum(map(len,alt))==415,"shift count")
    archived = {m:{} for m in cfg["order"]}
    missed = {m:Counter() for m in cfg["order"]}
    visits = Counter()
    old = {m:Counter() for m in ("original","uniform","adaptive","static")}
    old_splits = []
    retrospective = Census(data,tables,read_json(REPORT/"split_failure.json"))
    grid = OriginAudit(PARTITIONS/"inputs", cfg["order"])
    n=0
    for s in SPLITS:
        held = read_json(PARTITIONS/"inputs"/s/"sealed.json")
        train = read_json(PARTITIONS/"inputs"/s/"train.json")
        prior = next(((b,g.index([4,1,2])) for b,g in enumerate(held) if [4,1,2] in g),None)
        if prior is not None:
            old_splits.append(s)
        samples = replay[s]["starts"]
        require(replay[s]["held"] == held, "endpoint browser has different held-out starts")
        positions = [(0,53),(2,35),*((4,j) for j in [0,6,13,20,27,34])]
        require(samples==[[b,i,held[b][i]] for b,i in positions],"preselected ranks")
        for b,bucket in enumerate(held):
            for start in bucket:
                visits[b,tuple(start)] += SEEDS
        for seed in roster[s]:
            for m in cfg["order"]:
                timer.between()
                key = f"{s}-{seed}-{m}"
                raw,receipt = read_class(SEALED,meta,key)
                require(raw["full"],"Q tables not retained")
                proof = SEALED/"checks"/(key+".json")
                require(hash_file(proof)==audit["files"][key],"proof integrity")
                check = read_json(proof)
                require(check["input"]["raw"]==receipt["hash"] and
                        check["input"]["receipt"]==hash_file(SEALED/"receipts"/(key+".json")) and
                        check["proof"]["steps"]==40000 and check["proof"]["frames"]==21,"audit linkage")
                path = SEALED/"sealed"/(key+".json.gz")
                require(hash_file(path)==scores["files"][key],"score file digest")
                entry = read_json(path)
                vals = entry["data"]
                require(entry["lock"]==scores["lock"] and entry["key"]==key and
                        entry["digest"]==fingerprint(vals),"score metadata")
                curve = vals["curve"]
                grid.add(s, m, held, curve)
                endpoint(curve[-1],held)
                endpoint(vals["shift"],alt)
                if m in PEER:
                    retrospective.student(s,seed,m,raw["raw"],held,train,curve[-1])
                if prior is not None and m in old:
                    bb,ii=prior
                    actions=curve[-1]["traces"][bb][ii]
                    old[m][actions,outcome([4,1,2],actions)=="1"]+=1
                exhibit = replay[s]["seeds"][str(seed)][m]
                require(exhibit["actions"]==vals["examples"],"page has different examples")
                require(exhibit["endpoints"] == curve[-1]["traces"], "page has different endpoint commands")
                for row,texts in zip(curve,vals["examples"],strict=True):
                    for (b,i,state),text in zip(samples,texts,strict=True):
                        require(outcome(state,text)==row["bits"][b][i],"illustrative outcome")
                for lesson,action in zip(exhibit["lessons"],raw["raw"]["decisions"],strict=True):
                    if action is None:
                        require(lesson is None,"false initial lesson")
                    else:
                        tick,b,i,rule,p,ev=action
                        require(lesson==[tick,b,i,train[b][i],rule,round(p,9),ev],"incorrect lesson explanation")
                for b,(bucket,bits) in enumerate(zip(held,curve[-1]["bits"])):
                    for start,bit in zip(bucket,bits):
                        if bit=="0":
                            missed[m][b,tuple(start)]+=1
                metrics,exact,wins,macro,drop,_,final = counts(curve)
                practice,intervals,draws,success = training(raw["raw"])
                costs = expense(raw["raw"])
                shift = [bits.count("1")/len(bits) for bits in vals["shift"]["bits"]]
                common = lcm(*map(len,alt))
                exact["shift"] = sum(bits.count("1")*(common//len(bits)) for bits in vals["shift"]["bits"])
                exact["restricted_steps"] = metrics["restricted_steps"]
                row = dict(metrics,**practice,shift=mean(shift),teacher_s=receipt["teacher_s"],
                           training_s=receipt["training_s"],extra_steps=0)
                equals(exhibit,{k:row[k] for k in ("auc","end")},"displayed student")
                for i in range(5):
                    row["end_B"+str(i+1)] = final[i]
                    row["shift_B"+str(i+1)] = shift[i]
                    row["draws_B"+str(i+1)] = draws[i]
                    row["wins_B"+str(i+1)] = success[i]
                    row["steps_B"+str(i+1)] = sum(win[i] for win in costs)
                tables.check("students",(m,s,seed),row)
                for j,t in enumerate(TICKS):
                    metrics_at = dict(macro=macro[j],forget=drop[j])
                    for b in range(5):
                        metrics_at["B"+str(b+1)] = wins[j][b]/EVAL[b]
                        metrics_at["interval_draws_B"+str(b+1)] = intervals[j][b]
                        metrics_at["interval_steps_B"+str(b+1)] = costs[j][b]
                    tables.check("checkpoints",(m,s,seed,t),metrics_at)
                row.update(units=exact,curve=macro,fail_curve=drop,bucket_hits=wins,intervals=intervals,costs=costs)
                row["final_bits"]=curve[-1]["bits"]
                archived[m][s,seed] = row
                n+=1
        if n%112==0:
            print(f"Verified {n}/896 S records, endpoint paths and web replays.",flush=True)
    require(n==896,"wrong number of students")
    print(f"All {n * sum(EVAL):,} embedded endpoint paths match the archive.", flush=True)
    retrospective.finish()
    grid.finish(data["origins"], tables, data["comparisons"])
    case = data["prior_case"]
    require(case["start"]==[4,1,2] and case["splits"]==old_splits,"historical example")
    for method,seqs in old.items():
        actual=case["methods"][method]
        require({(r["actions"],r["soft"]):r["count"] for r in actual["paths"]}==seqs,
                "historical sequence counts")
        equals(actual,dict(trials=len(old_splits)*8,wins=sum(n for (_,ok),n in seqs.items() if ok)),
               "historical success")
    for m,counts_by_start in missed.items():
        result=data["failures"][m]
        require(result["count"]==sum(counts_by_start.values()) and result["states"]==len(counts_by_start),
                "missing failure states")
        cases=sorted(counts_by_start,key=lambda x:(-counts_by_start[x],x))[:15]
        for (b,state),row in zip(cases,result["cases"],strict=True):
            expected=dict(b=b,start=list(state),misses=counts_by_start[b,state],trials=visits[b,state],
                          all_methods={method:z[b,state] for method,z in missed.items()})
            require(expected==row,"failure example changed")
    return archived


def check_agreement(samples,data):
    require(set(data["agreement"])=={"adaptive-uniform","adaptive-static","uniform-original"},
            "descriptive comparisons")
    for name,pair in data["agreement"].items():
        x,y=name.split("-")
        totals=Counter()
        for i,n in enumerate(EVAL):
            counts=Counter()
            for student in samples[x]:
                left={j for j,v in enumerate(samples[x][student]["final_bits"][i]) if v=="1"}
                right={j for j,v in enumerate(samples[y][student]["final_bits"][i]) if v=="1"}
                counts.update(dict(both=len(left&right),neither=n-len(left|right),
                                   rescued=len(left-right),lost=len(right-left),total=n))
            equals(pair["buckets"][i],dict(counts,rate=(counts["rescued"]-counts["lost"])/counts["total"]),
                   "same-start changes")
            totals.update(counts)
        equals(pair["combined"],dict(totals,rate=(totals["rescued"]-totals["lost"])/totals["total"]),
               "all same-start changes")
        for metric,result in pair.get("influence",{}).items():
            deltas=data["comparisons"][name][metric]["splits"]
            expected={s:(sum(deltas.values())-value)/15 for s,value in deltas.items()}
            equals(result["variations"],expected,"omission estimate")
            effects={(s,k):samples[x][s,k]["units"][metric]-samples[y][s,k]["units"][metric]
                     for s,k in samples[x]}
            equals(result,dict(low=min(expected.values()),high=max(expected.values()),
                               wins=sum(v>0 for v in effects.values()),ties=sum(v==0 for v in effects.values()),
                               losses=sum(v<0 for v in effects.values())),"sensitivity range")
            worst=result["worst_pair"]
            same(effects[worst["split"],worst["seed"]],min(effects.values()),"least favorable pair")
            same(worst["effect"],min(effects.values())/((200 if metric=="auc" else 5)*DEN),"worst pair effect")
    print("Verified all same-start changes, the historical case and omission ranges.",flush=True)


def check_means(samples,roster,tables,data,*,splits=SPLITS):
    measures = ("auc","end","b5","worst","forget","peak_drop","restricted_steps","shift",
                "train_success","length","episodes","teacher_s","training_s","extra_steps")
    for m,group in samples.items():
        summary = data["table"][m]
        blocks = []
        for s in splits:
            stats = {k:mean(group[s,seed][k] for seed in roster[s]) for k in measures}
            blocks.append(stats)
            equals(data["by_split"][m][s],stats,"split means")
            tables.check("means",(m,s),stats)
        for k in measures:
            x = [r[k] for r in blocks]
            equals(summary[k],dict(n=16,mean=mean(x),sd=stdev(x)),"summary "+m+" "+k)
        same(summary["reached"],sum(r["reached"] is not None for r in group.values()),"attainment")
        for i in range(21):
            same(summary["macro"][i],mean(r["curve"][i] for r in group.values()),"group curve")
            same(summary["forgetting"][i],mean(r["fail_curve"][i] for r in group.values()),"group forgetting")
            for b in range(5):
                same(summary["buckets"][i][b],mean(r["bucket_hits"][i][b] for r in group.values())/EVAL[b],
                     "bucket curve")
                if i>0:
                    same(summary["heat"][i-1][b],mean(r["intervals"][i][b]/sum(r["intervals"][i]) for r in group.values()),
                         "heatmap")
                    same(data["interaction_shares"][m]["heat"][i-1][b],
                         mean(r["costs"][i][b] for r in group.values())/2000,"window step share")
        for b in range(5):
            same(data["interaction_shares"][m]["share"][b],
                 mean(r["steps_B"+str(b+1)] for r in group.values())/40000,"overall step share")
            same(summary["share"][b],mean(r["draws_B"+str(b+1)]/sum(r["draws_B"+str(i+1)] for i in range(5))
                                          for r in group.values()),"draw share")
    print("Split means, sample deviations, learning curves and allocation cells agree.",flush=True)


def check_effects(timer,samples,roster,tables,data,*,matched=False):
    # Unweighted random.choices uses floor(random()*population_size).
    rng = Random(731042 if matched else 734120)
    draws = [[int(rng.random()*16) for _ in range(16)] for _ in range(20000)]
    alt = read_json((RUNS/"042" if matched else PARTITIONS)/"inputs/shift.json")
    scales = dict(auc=200*DEN,end=5*DEN,b5=35,worst=DEN,forget=1,
                  restricted_steps=1,shift=5*lcm(*map(len,alt)))
    primary = {"adaptive-matched"} if matched else {"adaptive-uniform","uniform-original"}
    splits = [f"M{i:02d}" for i in range(1,17)] if matched else SPLITS
    seeds,tail = (5,250) if matched else (SEEDS,125)
    registered = data["config"]["plan"]["analysis"] if matched else data["analysis"]
    labels = ["-".join(p) for p in registered["primary"]+registered["secondary"]]
    require(len(labels)==(3 if matched else 10) and set(labels)==set(data["comparisons"])==set(data["bucket_effects"]),
            "wrong comparison roster")
    for contrast in labels:
        x,y = contrast.split("-")
        for bucket,metric in [(None,m) for m in scales]+[(b,m) for b in range(5) for m in ("auc","end")]:
            timer.between()
            key = metric if bucket is None else "bucket_"+metric
            def unit(m,s,k):
                value = samples[m][s,k]["units"][key]
                return value if bucket is None else value[bucket]
            denom = scales[metric] if bucket is None else EVAL[bucket]*(40 if metric=="auc" else 1)
            diff = {s:[unit(x,s,k)-unit(y,s,k) for k in roster[s]] for s in splits}
            points = {s:sum(row)/(seeds*denom) for s,row in diff.items()}
            vec = list(points.values())
            values = sorted(sum(map(vec.__getitem__,idx))/16 for idx in draws)
            high,low = values[19500],values[500]
            expected = dict(mean=mean(vec),sd=stdev(vec),positive=sum(v>0 for v in vec),negative=sum(v<0 for v in vec),
                            ties=vec.count(0),low=low,high=high)
            if bucket is None:
                result=data["comparisons"][contrast][metric]
                main = contrast in primary and metric in ("auc","end")
                expected.update(worst=min(points,key=points.get),best=max(points,key=points.get),
                                primary=int(main),pair_wins=sum(v>0 for row in diff.values() for v in row))
                if main:
                    out = ("gain" if values[tail]>0 and expected["positive"]>=12 else
                           "loss" if values[20000-tail]<0 and expected["negative"]>=12 else "unresolved")
                    expected.update(adjusted_low=values[tail],adjusted_high=values[20000-tail],verdict=out)
                else:
                    require("verdict" not in result,"unregistered primary claim")
                tables.check("effects",(contrast,metric),dict(expected,**points))
            else:
                result=data["bucket_effects"][contrast][metric][bucket]
                tables.check("buckets",(contrast,metric,"B"+str(bucket+1)),dict(expected,**points))
            equals(result,expected,contrast+" "+key)
            equals(result["splits"],points,"split differences")
            same(result["n"],16,"replicates must be whole partitions")
    print(f"All {len(labels)*17} intervals, signs and {len(primary)*2} multiplicity-adjusted decisions agree.",flush=True)


def embedded(html, tag):
    marker = f'<script id="{tag}" type="application/json">'
    require(html.count(marker) == 1, "missing or duplicated " + tag)
    return json.loads(html.split(marker, 1)[1].split("</script>", 1)[0])


def attachments(files, summary, report):
    require(set(files) == set(summary["exports"]), "incomplete embedded exports")
    for name, blob in files.items():
        require(Path(name).name == name and name.endswith(".csv"), "unexpected attachment path")
        dest = report / name
        require(hash_file(dest) == summary["exports"][name], "export digest " + name)
        require(zlib.decompress(b64decode(blob, validate=True)) == dest.read_bytes(), "CSV attachment " + name)


def profile_attachments(html, root):
    summary = embedded(html, "profileEvidence")
    files = embedded(html, "profileFiles")
    folder, report = root / "runs/042", root / "report"
    if not (folder / "scores.json").is_file() or not (report / "matched.json").is_file():
        require(summary is None and files == {}, "profile data without supporting records")
        return 0
    require(summary == read_json(report / "matched.json"), "supplementary payload differs")
    require(summary["config"] == read_json(folder / "config.json"), "supplementary parameters")
    for stage in ("scores", "lock"):
        require(summary["hashes"][stage] == hash_file(folder / (stage + ".json")), "supplementary " + stage)
    require(set(files) == {"matched_" + k + ".csv" for k in
                           ("buckets", "checkpoints", "effects", "exposure", "means", "students")},
            "supplementary attachments")
    attachments(files, summary, report)
    return len(files)


def verify(minutes,start):
    timer = Budget(minutes,ROOT,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(ROOT):
        data = read_json(REPORT/"multisplit.json")
        html = (REPORT/"multisplit.html").read_text(encoding="utf-8")
        payload = embedded(html, "evidence")
        files = embedded(html, "tables")
        attachments(files, data, REPORT)
        extra = profile_attachments(html, ROOT)
        print(f"Embedded evidence and {len(files)} main plus {extra} supplementary CSVs agree.", flush=True)
        replay = payload.pop("replay")
        examples = payload.pop("examples")
        require(payload==data and examples,"report payload differs")
        require("connect-src 'none'" in html and '<script src=' not in html,"page must stay offline")
        del payload,html,files
        roster = assignment_check(timer)
        tables = Tables(data)
        development(timer,roster,tables,data)
        archived = score_archive(timer,roster,tables,data,replay)
        check_agreement(archived,data)
        check_means(archived,roster,tables,data)
        check_effects(timer,archived,roster,tables,data)
        n = tables.finish()
        print(f"Verified {n:,} CSV rows, {len(examples)} selected examples, all saved comparisons. "
              f"Peak {(working_set_peak() or 0)/2**20:.1f} MiB.")


if __name__=="__main__":
    begin=monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=20)
    try:
        print("Python",sys.executable,"| stored synthetic data, offline | CPU threads=1",flush=True)
        verify(parser.parse_args().minutes,begin)
    except Pause as exc:
        print("Paused.",exc)
        sys.exit(1)
