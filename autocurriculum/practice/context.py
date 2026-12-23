"""Descriptive training context for held-out launches, read only after scoring."""
from collections import Counter
from statistics import fmean

from .decode import fuel_key
from .sharing import threshold


def trace_support(train, held, raw, outcome):
    """Count recorded pre-action states. No new decision, rollout or Q update."""
    key=fuel_key(raw["fuel"])
    errors=outcome["errors"]
    # Multiple different missed starts can pass through the same pooled row.
    events={}
    for e in errors:
        h,v,f=e["state"]
        group=key(h,v,f)
        if group!=e["group"]:
            raise ValueError("misidentified fuel group")
        row=events.setdefault((h,v),{}).setdefault(group, {})
        entry=row.setdefault(f,dict(visits=0,initial=0,same=0,lower=0,
                                    actions=[0]*3,soft=[0]*3))
        e["support"]=entry
    seen=set()
    reserves=Counter()
    for b,i,moves,result in raw["records"]:
        h,v,f=train[b][i]
        for j,ch in enumerate(moves):
            action=ord(ch)-48
            if j:
                seen.add((h,v,f))
            by_bin=events.get((h,v))
            if by_bin:
                group=key(h,v,f)
                reserves[h,v,group,action,f,result=="soft"]+=1
                for fuel,counts in by_bin.get(group,{}).items():
                    counts["visits"]+=1
                    counts["initial"]+=int(j==0)
                    counts["same"]+=int(f==fuel)
                    counts["lower"]+=int(f<fuel)
                    counts["actions"][action]+=1
                    counts["soft"][action]+=int(result=="soft")
            f-=action
            v+=action-1
            h+=v
    flags=outcome["curve"][-1]["bits"]
    coverage=[]
    for states,bits in zip(held,flags,strict=True):
        visited=sum(s in seen for s in states)
        failed=sum(s in seen and flag=="0" for s,flag in zip(states,bits,strict=True))
        coverage.append([visited,failed,len(states)-visited,bits.count("0")-failed])
    for e in errors:
        if (e["kind"]=="unvisited")!=(e["support"]["visits"]==0):
            raise ValueError("recorded support disagrees with unvisited classification")
        h,v,f=e["state"]
        action=e["action"]
        at=threshold((h,v,f),key,25-e["first"],action)
        prefix=(h,v,key(h,v,f),action)
        e["opens"]=at
        e["higher_tried"]=e["higher_soft"]=0
        if at is not None:
            for g in range(at,25):
                if key(h,v,g)!=prefix[2]:
                    break
                success=reserves[(*prefix,g,True)]
                e["higher_soft"]+=success
                e["higher_tried"]+=success+reserves[(*prefix,g,False)]
    return coverage


def coverage_table(rows,misses):
    summaries={}
    for name,group in rows.items():
        totals=[list(map(sum,zip(*series,strict=True)))
                for series in zip(*(x["coverage"] for x in group),strict=True)]
        seen,seen_bad,new,new_bad=map(sum,zip(*totals,strict=True))
        events=[e for e in misses if e["method"]==name and e["kind"]=="strict"]
        if seen_bad+new_bad!=sum(sum(x["counts"].values()) for x in group):
            raise ValueError("overlap counts do not sum to all endpoint failures")
        summaries[name]=dict(per_bucket=totals,seen=seen,seen_missed=seen_bad,
                             new=new,new_missed=new_bad,
                             strict=len(events),first=sum(e["first"]==1 for e in events),
                             no_exact=sum(not e["support"]["same"] for e in events),
                             opens=sum(e["opens"] is not None for e in events),
                             practiced=sum(e["higher_tried"]>0 for e in events),
                             landed=sum(e["higher_soft"]>0 for e in events),
                             avoidable_burn=sum(e["action"]>0 and 0 in e["possible"] for e in events),
                             preferred=dict(Counter(e["action"] for e in events)),
                             visits=fmean(e["support"]["visits"] for e in events) if events else None)
    return summaries


def compare_teaching(first,second):
    """Descriptors for two live students with a shared proposal stream."""
    shared_bucket=shared_launch=overlap=0
    for a,b in zip(first,second):
        overlap+=1
        if a[0]==b[0]:
            shared_bucket+=1
            shared_launch+=int(a[1]==b[1])
    return dict(common=overlap,same_bucket=shared_bucket,same_launch=shared_launch)
