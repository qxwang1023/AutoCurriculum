"""Exact support for counts of winning splits under a shared empirical resample."""
from collections import Counter
from itertools import product
from math import comb
from tools.orders_reference import ensure


def measures(n, width):
    return Counter(), [Counter() for _ in range(width)], n


def add(output, counts, common, weight):
    combined, single, n = output
    ensure(len(counts)==len(single) and 0<=common<=min(counts)<=max(counts)<=n,
           "win counts outside resample")
    ensure(weight>0, "invalid resample multiplicity")
    combined[min(counts),common] += weight
    for column,v in zip(single,counts,strict=True):
        column[v] += weight


def binomial(n, hits):
    return Counter({k:comb(n,k)*hits**k*(n-hits)**(n-k) for k in range(n+1)})


def validate(rows, result):
    joint, single, n = result
    ensure(n==len(rows) and sum(joint.values())==n**n, "incomplete empirical law")
    for column, values in zip(single,zip(*rows,strict=True),strict=True):
        ensure(column==binomial(n,sum(values)), "binomial marginal")
    same = Counter()
    for (_,common),weight in joint.items():
        same[common] += weight
    ensure(same==binomial(n,sum(all(row) for row in rows)), "common winner marginal")


def size(rows):
    ensure(rows, "empty partition mask sample")
    n, w = len(rows), len(rows[0])
    ensure(n>0 and w>0 and all(len(row)==w and all(x in (0,1) for x in row)
                               for row in rows), "invalid partition masks")
    groups = Counter(rows)
    partial = sum(0<sum(row)<w for row in groups)
    return {"splits":n, "masks":len(groups), "partial":partial,
            "allocations":comb(n+len(groups)-1, len(groups)-1),
            "max_layer":comb(n+partial-1,partial-1) if partial else 1}


def allocations(rows, guard=lambda:None):
    """Assign all multiplicities and count their ordered arrangements."""
    n, w = len(rows), len(rows[0])
    groups = sorted(Counter(rows).items())
    output = measures(n,w)
    probes = 0

    def visit(j, left, weight, columns, common):
        nonlocal probes
        row, count = groups[j]
        last = j+1 == len(groups)
        for k in ((left,) if last else range(left+1)):
            mass = weight*comb(left,k)*count**k
            larger = tuple(a+k*b for a,b in zip(columns,row,strict=True))
            intersection = common+(k if all(row) else 0)
            if last:
                probes += 1
                if probes%1024==0:
                    guard()
                add(output,larger,intersection,mass)
            else:
                visit(j+1,left-k,mass,larger,intersection)

    visit(0,n,1,(0,)*w,0)
    ensure(probes==size(rows)["allocations"], "allocation count")
    validate(rows,output)
    return output


def recurrence(rows, guard=lambda:None):
    """Convolve only partial winners, then interleave all-win and no-win rows."""
    width = len(rows[0])
    n = len(rows)
    output = measures(n,width)
    none = rows.count((0,)*width)
    every = rows.count((1,)*width)
    mixed = [r for r in rows if any(r) and not all(r)]
    current = {(0,)*width:1}
    for t in range(n+1):
        guard()
        ensure(sum(current.values())==len(mixed)**t, "wrong partial weight")
        # Remaining positions contribute the same value to every column.
        weights = [(k,comb(n,t)*comb(n-t,k)*every**k*none**(n-t-k))
                   for k in range(n-t+1)]
        following = Counter()
        for i,(values,weight) in enumerate(current.items()):
            if i%256==0:
                guard()
            for k,mass in weights:
                if mass:
                    add(output,tuple(x+k for x in values),k,weight*mass)
            if t<n:
                for row in mixed:
                    key = tuple(x+y for x,y in zip(values,row,strict=True))
                    following[key] += weight
        current = following
    validate(rows,output)
    return output


def literal(rows):
    """Independent ordered tuples on tiny fixtures only."""
    ensure(1<=len(rows)<=5, "use literal enumeration only on fixtures")
    n = len(rows)
    results = measures(n,len(rows[0]))
    for draw in product(rows,repeat=n):
        wins = tuple(map(sum,zip(*draw,strict=True)))
        add(results,wins,sum(all(row) for row in draw),1)
    validate(rows,results)
    return results
