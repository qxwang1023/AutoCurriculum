"""Exact marginal sign probabilities for paired means under the finite SH bootstrap.

All events compare integer totals with 0, including the boundary atom.  The
multivariate results are *bounds* on a shared word, not independent events.
"""
from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter
from fractions import Fraction
from itertools import accumulate, combinations, product
from math import gcd
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from tools.orders_count_proof import BOTH,DEN,RULES,load
from tools.orders_reference import ensure
from autocurriculum.codec import fingerprint,read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive,working_set_peak


def scaled(column):
    ensure(0<len(column)<=36 and all(type(x) is int for x in column),"integer scores")
    floor = min(column)
    width = gcd(*(x-floor for x in column)) or 1
    return floor,width,tuple((x-floor)//width for x in column)


def size(column):
    floor,width,values = scaled(column)
    n = len(values)
    cells = max(values)*(n//2)+1
    return (floor,width,cells,len(set(values)),cells*(n//2)*len(set(values)))


class Halves:
    """Exact CDF of two equally long independent halves of a word.

    Keep a histogram for only one half. Combine whole blocks by summing the
    mass of all complementary values up to a shifted integer threshold.
    """
    def __init__(self,column,guard):
        n = len(column)
        ensure(n%2==0,"even number of draws required")
        self.guard = guard
        self.total = n**n
        floor,self.step,values = scaled(column)
        self.offset = floor*n
        _,_,cells,_,work = size(column)
        ensure(cells<=200000 and work<=110000000,"split tail scan before enlarging support")
        hist = {0:1}
        freq = tuple(Counter(values).items())
        for j in range(1,n//2+1):
            guard()
            after = {}
            for i,(x,mass) in enumerate(hist.items()):
                if i%4096==4095:
                    guard()
                for v,k in freq:
                    y = x+v
                    after[y] = after.get(y,0)+k*mass
            hist = after
            ensure(sum(hist.values())==n**j and len(hist)<=cells,"half-word normalization")
            expected = sum(column)*j*n**(j-1)
            moment = sum((floor*j+x*self.step)*w for x,w in hist.items())
            ensure(moment==expected,"incorrect first moment")
        self.values = sorted(hist)
        self.weights = [hist[x] for x in self.values]
        self.prefix = list(accumulate(self.weights,initial=0))
        ensure(self.prefix[-1]**2==self.total and 2*moment*self.prefix[-1]==sum(column)*self.total,
               "entire word mass and expectation")
        self.states = len(hist)

    def cdf(self,x):
        ensure(type(x) is int,"integer boundary required")
        edge = (x-self.offset)//self.step
        total = 0
        for i,v in enumerate(self.values):
            if i%8192==0:
                self.guard()
            if v>edge:
                break
            total += self.weights[i]*self.prefix[bisect_right(self.values,edge-v)]
        return total

    def signs(self):
        negative,closed = self.cdf(-1),self.cdf(0)
        ensure(0<=negative<=closed<=self.total,"invalid zero atom")
        return negative,closed

    def check_quantiles(self,values):
        ensure(len(values)==2 and all(type(v) is int for v in values),"invalid exact ranks")
        for rank,q in zip((1,239),values,strict=True):
            ensure(self.cdf(q-1)*240 < rank*self.total <= self.cdf(q)*240,"published exact rank")


def active(columns):
    """If x<=y componentwise, Y<=0 implies X<=0 on every word. Keep first duplicate."""
    ensure(columns and all(len(col)==len(columns[0]) for col in columns),"unaligned scores")
    def covers(i,j):
        return (i<j or columns[i]!=columns[j]) and all(
            x<=y for x,y in zip(columns[i],columns[j],strict=True))
    return tuple(j for j in range(len(columns))
                 if not any(covers(i,j) for i in range(len(columns)) if i!=j))


def upper_by_tree(single,intersections):
    """A tree counts at most m-1 internal edges for any set of m occurring events."""
    group = [{i} for i in single]
    weight = 0
    for (i,j),mass in sorted(intersections.items(),key=lambda kv:-kv[1]):
        left = next(s for s in group if i in s)
        right = next(s for s in group if j in s)
        if left!=right:
            left.update(right)
            group.remove(right)
            weight += mass
    ensure(len(group)==1,"missing pair bounds")
    return sum(single.values())-weight


def bounds(columns,evaluate):
    keep = active(columns)
    ensure(len(keep)<=6,"too many active columns")
    single = {j:evaluate(columns[j]) for j in keep}
    # min of per-split scores can be lower than any one common-rule sum.
    relaxed = evaluate(tuple(map(min,zip(*(columns[j] for j in keep),strict=True))))
    guaranteed,possible = {},{}
    for i,j in combinations(keep,2):
        pairs = list(zip(columns[i],columns[j],strict=True))
        # max per draw dominates both sums, their sum is necessary for intersection.
        both = evaluate(tuple(max(a,b) for a,b in pairs))
        needed = evaluate(tuple(a+b for a,b in pairs))
        guaranteed[i,j] = both
        possible[i,j] = tuple(min(a,b,c) for a,b,c in zip(single[i],single[j],needed,strict=True))
        ensure(all(a<=b for a,b in zip(both,possible[i,j],strict=True)),"invalid joint bounds")
    out = []
    for k in range(2):
        marginal = {j:x[k] for j,x in single.items()}
        joint_lo = {key:x[k] for key,x in guaranteed.items()}
        joint_hi = {key:x[k] for key,x in possible.items()}
        lo = max(sum(marginal[j] for j in sub)-sum(joint_hi[p] for p in combinations(sub,2))
                 for n in range(1,len(keep)+1) for sub in combinations(keep,n))
        hi = min(relaxed[k],upper_by_tree(marginal,joint_lo))
        ensure(0<=max(marginal.values())<=lo<=hi<=sum(marginal.values()),"union bound")
        out.append((lo,hi))
    return out


def check_small(rows,guard):
    columns = tuple(zip(*rows,strict=True))
    n = len(rows)
    hist = [Counter() for _ in columns]
    joint = Counter()
    for draw in product(range(n),repeat=n):
        sums = [sum(col[i] for i in draw) for col in columns]
        for h,x in zip(hist,sums,strict=True):
            h[x] += 1
        joint[min(sums)] += 1
    def count(h,x):
        return sum(w for k,w in h.items() if k<=x)
    for col,h in zip(columns,hist,strict=True):
        law = Halves(col,guard)
        for x in range(min(h)-1,max(h)+2):
            ensure(law.cdf(x)==count(h,x),"literal half-word CDF")
        q = [next(k for k in sorted(h) if count(h,k)*240>=rank*n**n) for rank in (1,239)]
        law.check_quantiles(q)
    interval = bounds(columns,lambda v:Halves(v,guard).signs())
    for (lo,hi),x in zip(interval,(-1,0),strict=True):
        ensure(lo<=count(joint,x)<=hi,"literal shared-word bounds")
    return n**n


def trial(guard):
    rows = [(1,1,3,-1),(0,0,3,0),(-1,-1,2,3),(0,0,-1,0)]
    for data in (rows,[(0,)*6]*2,[(-5,1),(2,-3),(1,3),(2,0),(8,1),(1,-2)]):
        print("Exact small joint signs",check_small(data,guard))


def inputs(timer,folder):
    data,receipt = load(timer)
    with timer.batch():
        report = read_json(folder/"orders.json")
        main = report["analysis"]
        ensure(report["digest"]==fingerprint(main)==receipt["digest"] and main["denominator"]==DEN>0,
               "endpoint report and receipt")
        vectors = [tuple(line[k] for line in data["live-peer"]) for k in BOTH]
        for col,row in zip(vectors,main["effects"]["live-peer"]["both"]["rows"],strict=True):
            ensure(tuple(row["split"])==col and len(col)==36,"wrong integer split scores")
        quantiles = [x["endpoints"] for x in report["numerical"]["rows"]]
        return vectors,quantiles


def solve(timer,folder,estimate):
    columns,q = inputs(timer,folder)
    total = 36**36
    cache = {}
    print("Ordered words",total,"active",[RULES[j] for j in active(columns)])
    def evaluate(v,quantiles=None):
        if v not in cache:
            with timer.batch():
                if estimate:
                    print("Plan",len(cache)+1,"floor/unit/length/distinct/work",size(v))
                    cache[v] = (0,0)
                else:
                    law = Halves(v,timer.check)
                    result = law.signs()
                    if quantiles is not None:
                        law.check_quantiles(quantiles)
                    print("Marginal",len(cache)+1,"states",law.states,"strict/closed",*result)
                    cache[v] = result
        return cache[v]
    seen = {}
    for name,col,targets in zip(RULES,columns,q,strict=True):
        ensure(seen.setdefault(col,targets)==targets,"identical columns have different ranks")
        strict,closed = evaluate(col,targets)
        if not estimate:
            print(name,"negative/tied/nonpositive",strict,closed-strict,closed,
                  "probabilities",*(f"{float(Fraction(x,total)):.12e}" for x in
                                    (strict,closed-strict,closed)))
    extents = bounds(columns,evaluate)
    if not estimate:
        for event,(lo,hi) in zip(("negative","nonpositive"),extents,strict=True):
            print(event,"at least one",lo,hi,"unresolved",hi-lo,
                  "probabilities",*(f"{x/total:.12e}" for x in (lo,hi,hi-lo)))


def main():
    args = ArgumentParser(description=__doc__)
    stage = args.add_mutually_exclusive_group()
    stage.add_argument("--pilot",action="store_true")
    stage.add_argument("--size",action="store_true")
    args.add_argument("--minutes",type=float,default=20)
    args.add_argument("--preview",action="store_true")
    opt = args.parse_args()
    timer = ReplayBudget(opt.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        if opt.pilot:
            with timer.batch():
                trial(timer.check)
        else:
            solve(timer,ROOT/(".work/round6/preview" if opt.preview else "report"),opt.size)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
