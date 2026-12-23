"""Descriptive outcome checks. None of them affect a registered decision."""
from collections import Counter, defaultdict
from statistics import fmean

from .metrics import paired_values

CONTRASTS = (("live","yoked"),("live","clock"),("clock","legacy"))


def origins_summary(origins, order, cells):
    """Give a repeated launch one vote, with and without bucket weighting."""
    counts = Counter(b for b,h,v,f in origins)
    result = dict(observed=len(origins),buckets=[counts[i] for i in range(5)],methods={},deltas={})
    for m in order:
        measures = {}
        for field,col,scale in (("auc",1,2*cells),("end",2,1)):
            groups = [[] for _ in range(5)]
            for key,stats in origins.items():
                item = stats[m]
                groups[key[0]].append(item[col] / (scale*item[0]))
            measures[field] = dict(equal_starts=fmean(x for group in groups for x in group),
                                   equal_buckets=fmean(fmean(group) for group in groups))
        result["methods"][m] = measures
    for left,right in CONTRASTS:
        changes = {}
        for field,col,scale in (("auc",1,2*cells),("end",2,1)):
            positive = negative = 0
            for stats in origins.values():
                a,b = stats[left],stats[right]
                if a[0] != b[0]:
                    raise ValueError("unpaired start")
                positive += a[col]>b[col]
                negative += a[col]<b[col]
            series = result["methods"]
            changes[field] = dict(positive=positive, negative=negative, equal=len(origins)-positive-negative,
                                  equal_starts=series[left][field]["equal_starts"]-series[right][field]["equal_starts"],
                                  equal_buckets=series[left][field]["equal_buckets"]-series[right][field]["equal_buckets"])
        result["deltas"][left+"-"+right] = changes
    return result


def influence(rows):
    result = {}
    for left,right in CONTRASTS:
        contrasts = {}
        for metric in ("auc","end"):
            x,_ = paired_values(rows[left],rows[right],metric)
            values = [(sum(x.values())-t)/(len(x)-1) for t in x.values()]
            contrasts[metric] = [float(min(values)),float(max(values))]
        result[left+"-"+right] = contrasts
    return result


def schedule_sensitivity(rows, pairs, cfg):
    """Show the last common *checkpoint* before any recipient tail."""
    checkpoints = list(range(0,cfg["steps"]+1,cfg["stride"]))
    boundary = min(p["common_steps"] for p in pairs)
    k = max(i for i,x in enumerate(checkpoints) if x <= boundary)
    lookup = {(m,x["split"],x["seed"]):x for m in ("live","yoked") for x in rows[m]}
    stats = {}
    for mode,sub in (("all",pairs),("padded",[p for p in pairs if p["padded"]]),
                     ("truncated",[p for p in pairs if p["unused"]]),
                     ("equal",[p for p in pairs if not p["padded"] and not p["unused"]])):
        triples = []
        for p in sub:
            a,b = (lookup[m,p["split"],p["seed"]] for m in ("live","yoked"))
            triples.append([a["auc"]-b["auc"],a["end"]-b["end"],a["macro"][k]-b["macro"][k]])
        stats[mode] = dict(n=len(sub),delta=[fmean(col) for col in zip(*triples)] if sub else [])
    return dict(boundary=boundary,checkpoint=checkpoints[k],groups=stats,
                tail_steps=sum(x["tail_steps"] for x in pairs),
                share=sum(x["tail_steps"] for x in pairs)/(cfg["steps"]*len(pairs)))


def errors_summary(misses,origins):
    """Use paired flags, including failures whose first bad action moved."""
    by_key = {}
    states = defaultdict(Counter)
    actions = defaultdict(Counter)
    for e in misses:
        k = (e["split"],e["seed"],e["task"])
        if e["method"] in by_key.setdefault(k,{}):
            raise ValueError("duplicate endpoint error")
        by_key[k][e["method"]] = e["kind"]
        states[e["method"]][(e["b"],*e["start"])] += 1
        if e["kind"] == "strict":
            actions[e["method"]][(e["state"][2],e["action"])] += 1
    comparisons = {}
    for left,right in CONTRASTS:
        cells = Counter()
        for pair in by_key.values():
            x,y = pair.get(left,"soft"),pair.get(right,"soft")
            if x != "soft" or y != "soft":
                cells[x,y] += 1
        comparisons[left+"-"+right] = dict(
            gained=sum(n for (x,y),n in cells.items() if x=="soft"),
            lost=sum(n for (x,y),n in cells.items() if y=="soft"),
            both=sum(n for (x,y),n in cells.items() if "soft" not in (x,y)),
            transitions=[[x,y,n] for (x,y),n in sorted(cells.items())])
    hardest = {}
    for m,locations in states.items():
        top = sorted(locations,key=lambda k:(-locations[k],k))[:10]
        hardest[m] = [dict(start=k,count=locations[k],tries=origins[k][m][0]) for k in top]
    return dict(pairs=comparisons,most_misses=hardest,
                strict_actions={m:[[*k,n] for k,n in sorted(a.items())] for m,a in actions.items()})


def diagnostics(rows,peers,origins,misses,cfg):
    return dict(starts=origins_summary(origins,cfg["order"],cfg["steps"]//cfg["stride"]),
                leave_out=influence(rows),tail=schedule_sensitivity(rows,peers,cfg),
                errors=errors_summary(misses,origins))
