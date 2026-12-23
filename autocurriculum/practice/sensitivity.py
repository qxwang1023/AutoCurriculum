"""Prespecified gates stay in statistics. These checks are descriptive only."""
from collections import Counter, defaultdict
from statistics import fmean

from ..feedback.metrics import balance, paired_values
from ..feedback.sensitivity import schedule_sensitivity
from .context import coverage_table

CONTRASTS=(("live","yoked"),("live","clock"),("yoked","clock"),
           ("baseline","legacy"),("challenger","baseline"),("challenger","legacy"))


def resolve(name,clock):
    return clock if name=="clock" else name


def unique_starts(origins,order,clock):
    """Give each distinct observed launch one vote within its bucket."""
    counts=Counter(key[0] for key in origins)
    report=dict(observed=len(origins),buckets=[counts[b] for b in range(5)],methods={},deltas={})
    for m in order:
        values={}
        for field,k,scale in (("auc",1,40),("end",2,1)):
            pools=[[] for _ in range(5)]
            for key,group in origins.items():
                row=group[m]
                pools[key[0]].append(row[k]/(scale*row[0]))
            values[field]=dict(equal_starts=fmean(x for pool in pools for x in pool),
                               equal_buckets=fmean(map(fmean,pools)))
        report["methods"][m]=values
    for left,right in CONTRASTS:
        a,b=resolve(left,clock),resolve(right,clock)
        delta={}
        for field,k in (("auc",1),("end",2)):
            wins=losses=0
            for arm in origins.values():
                if arm[a][0]!=arm[b][0]:
                    raise ValueError("unpaired held-out condition")
                wins+=arm[a][k]>arm[b][k]
                losses+=arm[a][k]<arm[b][k]
            x,y=(report["methods"][m][field] for m in (a,b))
            delta[field]=dict(positive=wins,negative=losses,equal=len(origins)-wins-losses,
                              equal_starts=x["equal_starts"]-y["equal_starts"],
                              equal_buckets=x["equal_buckets"]-y["equal_buckets"])
        report["deltas"][left+"-"+right]=delta
    return report


def failure_pairs(misses,origins,clock):
    outcomes=defaultdict(dict)
    places=defaultdict(Counter)
    actions=defaultdict(Counter)
    for e in misses:
        m=e["method"]
        group=outcomes[e["split"],e["seed"],e["task"]]
        if m in group:
            raise ValueError("duplicate endpoint miss")
        group[m]=e["kind"]
        places[m][e["b"],*e["start"]]+=1
        if e["kind"]=="strict":
            actions[m][e["state"][2],e["action"]]+=1
    pairs={}
    for left,right in CONTRASTS:
        a,b=resolve(left,clock),resolve(right,clock)
        joint=Counter((s.get(a,"soft"),s.get(b,"soft")) for s in outcomes.values())
        joint.pop(("soft","soft"),None)
        pairs[left+"-"+right]=dict(gained=sum(n for (x,y),n in joint.items() if x=="soft"),
                                     lost=sum(n for (x,y),n in joint.items() if y=="soft"),
                                     both=sum(n for (x,y),n in joint.items() if "soft" not in (x,y)),
                                     transitions=[[*k,n] for k,n in sorted(joint.items())])
    difficult={}
    for m,counts in places.items():
        keys=sorted(counts,key=lambda k:(-counts[k],k))[:10]
        difficult[m]=[dict(start=k,count=counts[k],tries=origins[k][m][0]) for k in keys]
    return dict(pairs=pairs,most_misses=difficult,
                strict_actions={m:[[*k,n] for k,n in sorted(a.items())] for m,a in actions.items()})


def attribution(rows,payload):
    """Show early and late contributions to area, including the shared boundary."""
    output={}
    clock=payload["clock"]
    for left,right in CONTRASTS:
        a,b=resolve(left,clock),resolve(right,clock)
        x,y=(payload["table"][m]["macro"] for m in (a,b))
        diff=[u-v for u,v in zip(x,y,strict=True)]
        parts=[(u+v)/40 for u,v in zip(diff,diff[1:])]
        means,_=paired_values(rows[a],rows[b],"auc")
        if abs(sum(parts)-float(sum(means.values())/len(means)))>1e-12:
            raise ValueError("inconsistent area decomposition")
        output[left+"-"+right]=dict(points=diff,early=sum(parts[:4]),late=sum(parts[4:]))
    return output


def local_exposure(rows,peers,payload):
    """Apply the same checks without the averaging across partitions."""
    output=[]
    for split in payload["config"]["splits"]:
        def local(group):
            return [item for item in group if item["split"]==split]
        def summary(items):
            table={"n":len(items)}
            for metric in ("draw","step"):
                shares,windows=metric+"_share",metric+"_windows"
                table[shares]=list(map(fmean,zip(*(r[shares] for r in items),strict=True)))
                table[windows]=[list(map(fmean,zip(*block,strict=True)))
                                for block in zip(*(r[windows] for r in items),strict=True)]
            return table
        live=summary(local(rows["live"]))
        for mode in ("yoked","clock"):
            control=resolve(mode,payload["clock"])
            stats=balance(live,summary(local(rows[control])),payload["plan"]["match"],
                          local(peers) if mode=="yoked" else None)
            item=dict(split=split,control=mode,matched=stats["adequate"])
            for unit in ("step","draw"):
                item[unit+"_tv"]=stats[unit]["mean_tv"]
                item[unit+"_gap"]=stats[unit]["max_gap"]
            for field in ("overlap","task_tv"):
                item[field]=stats.get("peer",{}).get(field)
            for k in ("auc","end"):
                item[k]=payload["effects"]["live-"+mode][k]["splits"][split]
            output.append(item)
    return output


def diagnostics(rows,peers,origins,misses,alignment,payload):
    cfg=payload["config"]
    clock=payload["clock"]
    influence={}
    for a,b,metric in payload["plan"]["primary"]:
        changes,_=paired_values(rows[resolve(a,clock)],rows[resolve(b,clock)],metric)
        total=sum(changes.values())
        rest=[float((total-x)/(len(changes)-1)) for x in changes.values()]
        influence.setdefault(a+"-"+b,{})[metric]=[min(rest),max(rest)]
    paired={k:sum(row[k] for row in alignment) for k in ("common","same_bucket","same_launch")}
    return dict(starts=unique_starts(origins,cfg["order"],clock),leave_out=influence,
                tail=schedule_sensitivity(rows,peers,cfg),errors=failure_pairs(misses,origins,clock),
                coverage=coverage_table(rows,misses),alignment=paired,
                progress=attribution(rows,payload),local=local_exposure(rows,peers,payload))
