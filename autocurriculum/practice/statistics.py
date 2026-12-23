"""Eight registered R contrasts with equal weights for complete partitions."""
from ..feedback.inference import interval, resampling
from ..feedback.metrics import MAIN, balance, paired_values, summarize


def full_roster(rows,peers,cfg,plan):
    if list(cfg["order"])!=plan["arms"] or set(rows)!=set(plan["arms"]):
        raise ValueError("wrong R methods")
    roster=cfg["splits"]
    paired={(s,k) for s,seeds in roster.items() for k in seeds}
    if (set(roster)!={f"R{j:02}" for j in range(1,37)} or any(len(x)!=8 for x in roster.values())
            or len({k for _,k in paired})!=288 or cfg["binding"]["clock"] not in ("baseline","challenger")):
        raise ValueError("incomplete R study")
    for series in [*rows.values(),peers]:
        if len(series)!=288 or {(v["split"],v["seed"]) for v in series}!=paired:
            raise ValueError("missing or duplicate student in R")


def combine(x,y):
    return x if x==y else "unresolved"


def verdict(effect,checks):
    results={}
    for control in ("yoked","clock"):
        pair="live-"+control
        if not checks[control]["adequate"]:
            results[pair]="unmatched"
        else:
            results[pair]=combine(*(effect[pair][k]["verdict"] for k in ("auc","end")))
    for a,b in (("baseline","legacy"),("challenger","baseline")):
        results[a+"-"+b]=combine(effect[a+"-"+b]["end"]["verdict"],
                                 effect[b+"-"+a]["strict"]["verdict"])
    results["feedback"]=("unmatched" if "unmatched" in results.values() else
                         combine(results["live-yoked"],results["live-clock"]))
    return results


def analyze(rows,peers,cfg,plan,guard):
    full_roster(rows,peers,cfg,plan)
    clock=cfg["binding"]["clock"]
    def key(method):
        return clock if method=="clock" else method
    table,means,comparisons={},{},{}
    for method in cfg["order"]:
        table[method],means[method]=summarize(rows[method])
    exposures={k:balance(table["live"],table[key(k)],plan["match"],peers if k=="yoked" else None)
               for k in ("yoked","clock")}
    options=plan["analysis"]
    indices=resampling(len(cfg["splits"]),options)
    contrasts=list(dict.fromkeys((a,b) for a,b,_ in plan["primary"]))
    contrasts.extend([("challenger","legacy"),("yoked","clock")])
    for left,right in contrasts:
        change={}
        for metric in MAIN+("b5","worst","forget","restricted_steps","shift"):
            guard()
            vals,pairs=paired_values(rows[key(left)],rows[key(right)],metric)
            ordered={s:vals[s] for s in cfg["splits"]}
            primary=[left,right,metric] in plan["primary"]
            record=interval(ordered,indices,options,primary)
            record.update(pair_positive=sum(x>0 for x in pairs.values()),
                          pair_negative=sum(x<0 for x in pairs.values()),
                          pair_ties=sum(x==0 for x in pairs.values()))
            change[metric]=record
        comparisons[left+"-"+right]=change
    if sum(x["primary"] for values in comparisons.values() for x in values.values())!=8:
        raise ValueError("different primary family")
    return dict(table=table,by_split=means,effects=comparisons,match=exposures,
                verdict=verdict(comparisons,exposures),clock=clock)
