"""Prespecified exposure balance and paired inference for the independent study."""
from collections import Counter
from statistics import fmean

from ..codec import hash_file, read_json
from ..metrics import column_means
from ..multi.design import jobs, batch_key
from ..multi.failure import step_counts
from ..multi.inference import analyze
from ..multi.runner import load_batch
from ..multi.seal import saved
from ..multi.tables import check_examples, student_record
from .plan import inputs


def distance(left,right):
    return .5*sum(abs(a-b) for a,b in zip(left,right,strict=True))


def balance(table,costs,plan):
    a,b = table["adaptive"],table["matched"]
    variation = [distance(x,y) for x,y in zip(a["heat"],b["heat"],strict=True)]
    mean_tv = fmean(variation)
    gap = abs(a["share"][4]-b["share"][4])
    adequate = mean_tv<=plan["max_mean_tv"] and gap<=plan["max_B5_gap"]
    return dict(adequate=adequate,window_tv=variation,mean_tv=mean_tv,b5_gap=gap,
                b5_step_gap=abs(costs["adaptive"]["share"][4]-costs["matched"]["share"][4]))


def summarize(folder,cfg,meta,digest,timer):
    scores = read_json(folder/"scores.json")
    if scores["lock"]!=digest or set(scores["files"])!=set(meta["jobs"]):
        raise ValueError("incomplete mechanism score archive")
    groups = {m:[] for m in cfg["order"]}
    missed = {m:Counter() for m in groups}
    alt = inputs(folder,meta,None,"shift")
    prior = None
    for split,seed,m in jobs(cfg):
        timer.between()
        if split!=prior:
            held = inputs(folder,meta,split,"sealed")
            prior = split
        key = batch_key(split,seed,m)
        result = saved(folder,key,digest,scores["files"][key])
        check_examples(result,held,alt,cfg,missed[m])
        record,stamp = load_batch(folder,meta,key)
        row = student_record(split,seed,record,stamp,result,cfg)
        row["charged"] = step_counts(record["raw"]["records"],cfg["steps"],cfg["stride"])
        groups[m].append(row)
    plan = cfg["plan"]
    report = analyze(groups,cfg,plan["analysis"],timer.between)
    interactions = {}
    for m,rows in groups.items():
        heat = [column_means([[n/cfg["stride"] for n in win] for win in window])
                for window in zip(*(row["charged"] for row in rows),strict=True)]
        interactions[m] = dict(heat=heat,share=column_means(heat))
    paired = report["comparisons"]["adaptive-matched"]
    verdicts = {paired[k]["verdict"] for k in plan["analysis"]["endpoints"]}
    joint = next(iter(verdicts)) if len(verdicts)==1 else "unresolved"
    report.update(config=cfg,fit=meta["fit"]["historical_steps"],primary_verdict=joint,
                  hashes=dict(lock=digest,identity=meta["identity"],scores=hash_file(folder/"scores.json")),
                  missed={m:sum(c.values()) for m,c in missed.items()},
                  interaction_shares=interactions,balance=balance(report["table"],interactions,plan))
    return report,groups
