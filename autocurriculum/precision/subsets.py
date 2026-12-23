"""Descriptive within-panel vote fragility. Keep every donor and recipient together."""
from itertools import combinations
from math import comb,fsum,lcm

from ..feedback.metrics import paired_values


def count_signs(values,n):
    if not values or n<1 or n>len(values):
        raise ValueError("invalid dyad sample size")
    scale=lcm(*(v.denominator for v in values))
    units=[v.numerator*(scale//v.denominator) for v in values]
    positive=ties=0
    for subset in combinations(units,n):
        value=sum(subset)
        positive+=value>0
        ties+=value==0
    total=comb(len(values),n)
    return dict(total=total,positive=positive,ties=ties,negative=total-positive-ties)


def conditional(records,threshold):
    """Unnormalized polynomial coefficients count all independent subset choices."""
    if not records or not 1<=threshold<=len(records):
        raise ValueError("invalid vote threshold")
    denominator=1
    counts=[1]
    for r in records:
        n,good=r["total"],r["positive"]
        if n<=0 or min(good,r["negative"],r["ties"])<0 or good+r["negative"]+r["ties"]!=n:
            raise ValueError("incomplete sign tally")
        next_counts=[0]*(len(counts)+1)
        for j,v in enumerate(counts):
            next_counts[j]+=v*(n-good)
            next_counts[j+1]+=v*good
        counts=next_counts
        denominator*=n
    if sum(counts)!=denominator:
        raise ValueError("lost combinations")
    return dict(positive=fsum(r["positive"]/r["total"] for r in records),
                ties=fsum(r["ties"]/r["total"] for r in records),
                negative=fsum(r["negative"]/r["total"] for r in records),
                at_least=sum(counts[threshold:])/denominator,
                distribution=[n/denominator for n in counts])


def census(view,rows,guard):
    results={}
    cfg=view["config"]
    plan=view["plan"]
    for a,b,k in plan["primary"]:
        label=a+"-"+b
        _,pairs=paired_values(rows[a],rows[b],k)
        votes=[]
        for size in plan["groups"]:
            records={}
            for s,ids in cfg["splits"].items():
                guard()
                if len(ids)!=32 or len(set(ids))!=32:
                    raise ValueError("incomplete paired block")
                units=[pairs[s,x]+pairs[s,y] for x,y in zip(ids[::2],ids[1::2],strict=True)]
                records[s]=count_signs(units,size//2)
            totals=conditional(list(records.values()),plan["analysis"]["positive_splits"])
            if size==32 and any(totals[name]!=view["effects"][label][k][name]
                                for name in ("positive","negative","ties")):
                raise ValueError("changed full vote")
            votes.append(dict(size=size,partitions=records,**totals))
        results.setdefault(label,{})[k]=votes
    return results


def export(view):
    for key,metrics in view["subsets"].items():
        for metric,series in metrics.items():
            for r in series:
                for s,entry in r["partitions"].items():
                    yield dict(contrast=key,metric=metric,size=r["size"],split=s,**entry)
