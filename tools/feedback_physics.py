"""Read-only, retrospective checks independent of the environment and score code.

No agent, policy or replayed Q updates are involved. Dynamics use the recorded
actions, with a Boolean fuel-constrained search for the first irreversible one.
"""
from bisect import bisect_right
from functools import lru_cache
from itertools import product
from random import Random


def require(condition, context):
    if not condition:
        raise ValueError(context)


@lru_cache(maxsize=100_000)
def recoverable(h, v, f, ticks):
    if f < 0 or h > 40:
        return False
    if h <= 0:
        return v >= -1
    if ticks == 0:
        return False
    for dv in (-1, 0, 1):
        if dv + 1 <= f and recoverable(h+v+dv,v+dv,f-1-dv,ticks-1):
            return True
    return False


def all_starts(first=1, last=16):
    buckets = [[] for _ in range(5)]
    for h,v in product(range(first,last+1), range(-4,2)):
        fuels = [f for f in range(25) if recoverable(h,v,f,24)]
        if not fuels:
            continue
        for f in fuels:
            reserve = f - fuels[0]
            b = 4-bisect_right([2,5,9,14],reserve)
            buckets[b].append([h,v,f])
    return buckets


def partition(buckets, seed):
    result = dict(train=[],dev=[],sealed=[])
    rng = Random(seed)
    for items in buckets:
        order = list(items)
        rng.shuffle(order)
        span = len(order)//5
        result["sealed"].append(sorted(order[:span]))
        result["dev"].append(sorted(order[span:span*2]))
        result["train"].append(sorted(order[span*2:]))
    return result


@lru_cache(maxsize=65536)
def verdict(start, path):
    h,v,f = start
    if not 0 < len(path) <= 24:
        raise ValueError("invalid flight length")
    for t,c in enumerate(path,1):
        a = ord(c)-48
        if not 0 <= a <= min(2,f):
            raise ValueError("illegal thrust")
        h,v,f = h+v+a-1,v+a-1,f-a
        if h <= 0 or h > 40 or t == 24:
            require(t == len(path),"actions after termination")
            return "1" if h <= 0 and v >= -1 else "0"
    raise ValueError("incomplete flight")


def check_miss(start, path, entry, cuts):
    h,v,f = start
    require(verdict(tuple(start),path)=="0","declared miss succeeded")
    for t,c in enumerate(path,1):
        moves = [a for a in range(min(2,f)+1)
                 if recoverable(h+v+a-1,v+a-1,f-a,24-t)]
        a = int(c)
        if a not in moves:
            require(bool(moves) and entry["first"]==t and entry["state"]==[h,v,f]
                    and entry["possible"]==moves and entry["action"]==a,
                    "wrong first loss of feasibility")
            group = cuts(h,v,f) if callable(cuts) else bisect_right(cuts,f)
            require(entry["group"]==group,"wrong fuel group")
            row = entry["row"]
            if row is None:
                require(entry["kind"]=="unvisited" and a==0,"unvisited row")
            else:
                values = row[:f+1]
                best = max(values)
                kind = "tie" if values.count(best)>1 else "strict"
                require(entry["kind"]==kind and values.index(best)==a,"error classification")
            return
        h,v,f = h+v+a-1,v+a-1,f-a
    raise ValueError("no irreversible action found")
