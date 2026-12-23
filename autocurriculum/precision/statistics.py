"""The four Z decisions. Never pool panels or select a smaller seed block."""
from collections import Counter
from fractions import Fraction
from statistics import fmean

from ..feedback.inference import interval, resampling
from ..feedback.measure import KINDS, exact
from ..feedback.metrics import balance, paired_values, shares, summarize
from ..metrics import evaluate_curve

CONTROLS=("yoked","clock")
METRICS=("auc","end")


def measure(split,student,cost,outcome,target):
    if (student["seed"]!=outcome["seed"] or student["method"]!=outcome["method"]
            or [p["step"] for p in outcome["curve"]]!=list(range(0,40001,2000))
            or any(list(map(len,p["bits"]))!=[107,89,71,53,35] for p in outcome["curve"])):
        raise ValueError("wrong student or checkpoint series")
    rates=exact(outcome)
    curve=evaluate_curve(outcome["curve"],target)
    if any(abs(curve[m]-float(rates[m]))>1e-12 for m in METRICS):
        raise ValueError("inconsistent exact score")
    counts=Counter(e["kind"] for e in outcome["errors"])
    n=student["episodes"]
    result=dict(method=student["method"],split=split,seed=student["seed"],exact=rates,
                counts={k:counts[k] for k in KINDS},**curve)
    result.update({k:float(v) for k,v in rates.items()})
    result.update(shift=fmean(s.count("1")/len(s) for s in outcome["shift"]),
                  train_success=sum(student["wins"])/n,length=(40000-student["cut"])/n,
                  training_s=cost[0],teacher_s=cost[1],episodes=n,
                  draw_count=n+int(bool(student["cut"])),distinct=student["distinct"])
    for source,kind in (("draws","draw"),("paid","step")):
        matrix=student[source]
        result[kind+"_share"]=shares(list(map(sum,zip(*matrix,strict=True))))
        result[kind+"_windows"]=list(map(shares,matrix))
    return result


def block_comparisons(pairs,roster,sizes):
    """Compute complete 8, 16 and 32-seed strata in preassigned order."""
    result=[]
    for size in sizes:
        for start in range(0,32,size):
            block={}
            for split,ids in roster.items():
                values=[pairs[split,i] for i in ids[start:start+size]]
                if len(values)!=size or not all(isinstance(x,Fraction) for x in values):
                    raise ValueError("incomplete or inexact block")
                block[split]=sum(values)/size
            values=list(block.values())
            result.append(dict(size=size,offset=start,mean=float(sum(values)/len(values)),
                               positive=sum(x>0 for x in values),negative=sum(x<0 for x in values),
                               ties=values.count(0),splits={s:float(x) for s,x in block.items()}))
    return result


def gated(effects,matches):
    labels={}
    for m in CONTROLS:
        key="live-"+m
        votes={effects[key][k]["verdict"] for k in METRICS}
        labels[key]=("unmatched" if not matches[m]["adequate"] else
                     next(iter(votes)) if len(votes)==1 else "unresolved")
    votes=set(labels.values())
    labels["feedback"]=("unmatched" if "unmatched" in votes else
                        next(iter(votes)) if len(votes)==1 else "unresolved")
    return labels


def analyze(cfg,plan,rows,peers,guard):
    order=[(s,v) for s,ids in cfg["splits"].items() for v in ids]
    if (len(cfg["splits"])!=36 or any(len(ids)!=32 for ids in cfg["splits"].values())
            or len({v for _,v in order})!=1152 or set(rows)!={"live","yoked","clock"}
            or any([(x["split"],x["seed"]) for x in group]!=order for group in [*rows.values(),peers])):
        raise ValueError("incomplete enrolled population")
    table,by_split={},{}
    for m in cfg["order"]:
        guard()
        table[m],by_split[m]=summarize(rows[m])
    matches={k:balance(table["live"],table[k],plan["match"],peers if k=="yoked" else None)
             for k in CONTROLS}
    settings=plan["analysis"]
    draws=resampling(len(cfg["splits"]),settings)
    effects,blocks={},{}
    for a,b,k in plan["primary"]:
        guard()
        key=a+"-"+b
        changes,pairs=paired_values(rows[a],rows[b],k)
        ordered={s:changes[s] for s in cfg["splits"]}
        test=interval(ordered,draws,settings,True)
        limits=[float((sum(changes.values())-x)/35) for x in changes.values()]
        test.update(leave_out=[min(limits),max(limits)],pair_positive=sum(x>0 for x in pairs.values()),
                    pair_ties=sum(x==0 for x in pairs.values()),pair_negative=sum(x<0 for x in pairs.values()))
        nested=block_comparisons(pairs,cfg["splits"],plan["groups"])
        if nested[-1]["splits"]!=test["splits"]:
            raise ValueError("full panel mismatch")
        effects.setdefault(key,{})[k]=test
        blocks.setdefault(key,{})[k]=nested
    return dict(table=table,by_split=by_split,match=matches,blocks=blocks,
                effects=effects,verdict=gated(effects,matches))
