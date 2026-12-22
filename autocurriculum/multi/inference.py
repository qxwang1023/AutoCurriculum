"""Registered split-level inference. Each split, not each flight, is a replicate."""
from random import Random
from statistics import fmean, stdev

from ..metrics import column_means


METRICS = ("auc","end","b5","worst","forget","peak_drop","restricted_steps","shift",
           "train_success","length","episodes","teacher_s","training_s","extra_steps")
EFFECTS = ("auc","end","b5","worst","forget","restricted_steps","shift")


def resamples(size, design):
    rng=Random(design["bootstrap_seed"])
    return [rng.choices(range(size), k=size) for _ in range(design["resamples"])]


def effect(split_values, design, draws, primary):
    n=len(split_values)
    if n<2 or len(draws)!=design["resamples"]:
        raise ValueError("incomplete resampling plan")
    values=tuple(split_values.values())
    boot=sorted(sum(values[i] for i in group)/n for group in draws)
    (a,b),(c,d)=design["intervals"]
    result=dict(n=n,mean=fmean(values),sd=stdev(values),low=boot[a],high=boot[b],
                positive=sum(v>0 for v in values),ties=values.count(0),negative=sum(v<0 for v in values),
                splits=split_values,worst=min(split_values,key=split_values.get),
                best=max(split_values,key=split_values.get),primary=primary)
    if primary:
        required=design["positive_splits"]
        result.update(adjusted_low=boot[c],adjusted_high=boot[d],verdict="unresolved")
        if boot[c]>0 and result["positive"]>=required:
            result["verdict"]="gain"
        if boot[d]<0 and result["negative"]>=required:
            result["verdict"]="loss"
    return result


def complete_roster(rows, cfg):
    expected=[(s,k) for s,seeds in cfg["splits"].items() for k in seeds]
    if len(set(expected))!=len(expected) or len(set(k for _,k in expected))!=len(expected):
        raise ValueError("a training seed occurs more than once")
    if set(rows)!=set(cfg["order"]):
        raise ValueError("missing confirmation methods")
    for name,records in rows.items():
        index={(r["split"],r["seed"]) for r in records}
        if len(records)!=len(expected) or index!=set(expected):
            raise ValueError("incomplete paired students for " + name)
        for r in records:
            if r["steps"]!=list(range(0,cfg["steps"]+1,cfg["stride"])):
                raise ValueError("unregistered evaluation clock")


def delta(a,b,metric,split,seeds,col=None):
    def value(row):
        if col is not None:
            return row["exact"]["bucket_"+metric][col]
        return row["exact"].get(metric,row[metric])
    return float(sum(value(a[split,k])-value(b[split,k]) for k in seeds)/len(seeds))


def analyze(rows,cfg,design,guard):
    complete_roster(rows,cfg)
    names=cfg["order"]
    if names!=design["methods"]:
        raise ValueError("unexpected method order")
    splits=list(cfg["splits"])
    draws=resamples(len(splits),design)
    table,by_split,comparisons,bucket_effects={},{},{},{}
    for m in names:
        guard()
        students=rows[m]
        groups={s:[r for r in students if r["split"]==s] for s in splits}
        by_split[m]={s:{k:fmean(r[k] for r in group) for k in METRICS}
                     for s,group in groups.items()}
        aggregates={}
        for k in METRICS:
            values=[row[k] for row in by_split[m].values()]
            aggregates[k]=dict(mean=fmean(values),sd=stdev(values),n=len(values))
        aggregates["reached"]=sum(r["reached"] is not None for r in students)
        aggregates["n"]=len(students)
        for series in ("macro","forgetting"):
            aggregates[series]=column_means([r[series] for r in students])
        aggregates["buckets"]=[column_means(group)
                               for group in zip(*(r["by_bucket"] for r in students),strict=True)]
        aggregates["heat"]=[column_means([[v/sum(counts) for v in counts] for counts in window])
                            for window in zip(*(r["starts"] for r in students),strict=True)]
        aggregates["share"]=column_means([[v/sum(r["draws"]) for v in r["draws"]] for r in students])
        table[m]=aggregates
    for left,right in design["primary"]+design["secondary"]:
        a={(r["split"],r["seed"]):r for r in rows[left]}
        b={(r["split"],r["seed"]):r for r in rows[right]}
        results={}
        for metric in EFFECTS:
            guard()
            values={s:delta(a,b,metric,s,cfg["splits"][s]) for s in splits}
            primary=[left,right] in design["primary"] and metric in design["endpoints"]
            results[metric]=effect(values,design,draws,primary)
            results[metric]["pair_wins"]=sum(a[k]["exact"].get(metric,a[k][metric]) >
                                              b[k]["exact"].get(metric,b[k][metric]) for k in a)
        comparisons[left+"-"+right]=results
        buckets = {}
        for metric in ("auc","end"):
            buckets[metric] = []
            for col in range(5):
                guard()
                values = {s:delta(a,b,metric,s,cfg["splits"][s],col) for s in splits}
                buckets[metric].append(effect(values,design,draws,False))
        bucket_effects[left+"-"+right]=buckets
    return dict(table=table,by_split=by_split,comparisons=comparisons,bucket_effects=bucket_effects)
