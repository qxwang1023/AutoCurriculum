"""Post-selection, descriptive sensitivity and same-start agreement checks."""
from collections import Counter
from statistics import fmean

from ..codec import read_json
from .design import batch_key, load_pool
from .seal import saved

PRIOR_START = (4,1,2)
PAIRS = ("uniform-original","adaptive-uniform","adaptive-static")


def leave_one_out(values):
    if len(values)<2:
        raise ValueError("two or more splits are needed")
    averages = {s:fmean(value for key,value in values.items() if key!=s) for s in values}
    low = min(averages,key=averages.get)
    high = max(averages,key=averages.get)
    return dict(low=averages[low],high=averages[high],omit_for_low=low,omit_for_high=high,
                variations=averages)


def influence(rows,left,right,metrics):
    ref = {(row["split"],row["seed"]):row for row in rows[right]}
    result = {}
    for metric in ("auc","end"):
        values = {}
        for row in rows[left]:
            key = row["split"],row["seed"]
            values[key] = row["exact"][metric]-ref[key]["exact"][metric]
        worst = min(values,key=values.get)
        result[metric] = dict(**leave_one_out(metrics[metric]["splits"]),
                              wins=sum(x>0 for x in values.values()),ties=sum(x==0 for x in values.values()),
                              losses=sum(x<0 for x in values.values()),
                              worst_pair=dict(split=worst[0],seed=worst[1],effect=float(values[worst])))
    return result


def changes(matrix):
    names = {"00":"neither","01":"lost","10":"rescued","11":"both"}
    result = {key:matrix[pair] for pair,key in names.items()}
    result["total"] = sum(result.values())
    result["rate"] = (result["rescued"]-result["lost"])/result["total"]
    return result


def supplementary(root,folder,cfg,assignment,digest,students,results,timer):
    index = read_json(folder/"scores.json")
    comparison = results["comparisons"]
    pairs = {k:[Counter() for _ in range(5)] for k in PAIRS}
    methods = ("original","uniform","adaptive","static")
    frequencies = {m:Counter() for m in methods}
    success = {m:0 for m in methods}
    seen = []
    for s,seeds in cfg["splits"].items():
        timer.between()
        starts = load_pool(root,assignment,s,"sealed")
        position = next(((b,row.index(PRIOR_START)) for b,row in enumerate(starts) if PRIOR_START in row),None)
        if position is not None:
            seen.append(s)
        for seed in seeds:
            timer.between()
            groups = {}
            for m in methods:
                key = batch_key(s,seed,m)
                end = saved(folder,key,digest,index["files"][key])["curve"][-1]
                groups[m] = end["bits"]
                if position is not None:
                    b,i = position
                    solution = end["traces"][b][i]
                    bit = end["bits"][b][i]
                    success[m] += int(bit)
                    frequencies[m][solution,bit] += 1
            for name,counters in pairs.items():
                a,b = name.split("-")
                for i,counts in enumerate(counters):
                    counts.update(x+y for x,y in zip(groups[a][i],groups[b][i],strict=True))
    examples = {}
    for m,freq in frequencies.items():
        paths = [dict(actions=k[0],soft=k[1]=="1",count=n) for k,n in sorted(freq.items(),key=lambda x:(-x[1],x[0]))]
        examples[m] = dict(wins=success[m],trials=sum(freq.values()),paths=paths)
    out = {}
    for name,counters in pairs.items():
        buckets = [changes(c) for c in counters]
        if abs(fmean(b["rate"] for b in buckets)-comparison[name]["end"]["mean"])>1e-13:
            raise ValueError("matched outcomes do not reproduce macro effect")
        out[name] = dict(buckets=buckets,combined=changes(sum(counters,Counter())))
        if name in PAIRS[:2]:
            left,right = name.split("-")
            out[name]["influence"] = influence(students,left,right,comparison[name])
    return dict(agreement=out,prior_case=dict(start=PRIOR_START,splits=seen,methods=examples))
