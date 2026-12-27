"""Refine the SH mean-sign union on a common word by conditioning on row types.

A has unequal first two scores, B equal first two and a different third, C
three equal scores.  Compute min for the first two *only* after summing A.
"""
from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter
from itertools import product
from math import comb,gcd
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from tools.orders_count_proof import RULES
from tools.orders_sign_tail import Halves,active,inputs
from tools.orders_reference import ensure
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive,working_set_peak


def groups(columns):
    ensure(active(columns)==(0,2,3,4) and columns[0]==columns[1],"endpoint domination")
    x,y,z = [columns[RULES.index(o)] for o in ("102","120","201")]
    unit = gcd(*x,*y,*z) or 1
    classes = [],[],[]
    for row in zip(x,y,z,strict=True):
        a,b,c = [v//unit for v in row]
        if a!=b:
            classes[0].append((a,b,c))
        elif b!=c:
            classes[1].append((a,b,c))
        else:
            classes[2].append(a)
    ensure(tuple(map(len,classes))==(7,7,22),"endpoint row classes")
    print("Three-score unit",unit,"class sizes",list(map(len,classes)))
    return classes


def common(values,n,guard):
    """Complete univariate distribution for every length. No sign pruning."""
    ensure(values and n<=36,"missing common scores")
    step = gcd(*values) or 1
    ensure(n*(max(values)-min(values))//step<=4096,"unbounded common support")
    out = [{0:1}]
    freq = Counter(values)
    for k in range(1,n+1):
        guard()
        current = Counter()
        for s,m in out[-1].items():
            for x,a in freq.items():
                current[s+x] += m*a
        ensure(sum(current.values())==len(values)**k and
               sum(v*m for v,m in current.items())==sum(values)*k*len(values)**(k-1),
               "common group normalization")
        out.append(dict(current))
    return out


def blocks(rows,n,minimum,guard):
    """Retain exactly the partial words with any chance of a nonpositive total."""
    ensure(rows and 0<n<=36 and min(map(min,rows))>=minimum,"invalid bound for completion")
    freq = Counter(rows)
    current = {(0,0,0):1}
    lost = 0
    work = 0
    for k in range(n+1):
        guard()
        ensure(sum(current.values())+lost==len(rows)**k,"retained and discarded mass")
        merged = {}
        for j,((x,y,z),m) in enumerate(current.items()):
            if j%4096==4095:
                guard()
            key = min(x,y),z
            merged[key] = merged.get(key,0)+m
        ensure(sum(merged.values())==sum(current.values()),"lost minimum pair")
        yield merged,len(current),work
        if k==n:
            break
        new = {}
        lost *= len(rows)
        ceiling = -(n-k-1)*minimum
        for j,((x,y,z),m) in enumerate(current.items()):
            if j%1024==0:
                guard()
                ensure(len(new)<=420000,"joint sign support budget")
            for (a,b,c),weight in freq.items():
                work += 1
                u,v,w = x+a,y+b,z+c
                if min(u,v,w)>ceiling:
                    lost += m*weight
                else:
                    key = u,v,w
                    new[key] = new.get(key,0)+m*weight
        current = new


def contract(block,other_min,cmin):
    """Discard all pairs which cannot win even with the best residual word."""
    return [(x,y,m) for (x,y),m in block.items() if x+other_min[0]<=-cmin or y+other_min[1]<=-cmin]


def minima(block):
    return (min(x for x,_ in block),min(y for _,y in block)) if block else (0,0)


def possible(first,second,cut,guard):
    """Upper bound on direct pairs for a single length triple (a,b,c)."""
    x,y = [sorted(t) for t in zip(*(r[:2] for r in second),strict=True)]
    total = 0
    for i,(p,q,_) in enumerate(first):
        if i%8192==8191:
            guard()
        total += min(len(x),bisect_right(x,cut-p)+bisect_right(y,cut-q))
    return total


def size_pair(aa,bb,c,guard):
    if not aa or not bb:
        return {}
    common_min = min(c)
    part = contract(aa,minima(bb),common_min)
    other = contract(bb,minima(aa),common_min)
    if not part or not other:
        return {}
    feasible = possible(part,other,-common_min,guard)
    direct = len(part)*len(other)
    cells = len(c)*min(len(part),len(other))
    return dict(direct=direct,feasible=feasible,cells=cells,
                queries=max(len(part),len(other)),hybrid=min(cells,feasible),pairs=1)


def literal(a,b,c,n,guard):
    """Small independent fixture with all ordered words."""
    rows = a+b+[(v,v,v) for v in c]
    ensure(len(rows)**n<=200000,"fixture too large")
    result = [0,0]
    for i,word in enumerate(product(rows,repeat=n)):
        if i%1024==0:
            guard()
        minimum = min(map(sum,zip(*word,strict=True)))
        result[0] += int(minimum<0)
        result[1] += int(minimum<=0)
    return result


def direction(first,second,c,axis,guard,mode="auto"):
    """Count words whose minimum uses this axis. Give exact ties to axis zero.

    A row (x,y) supplies x if its x-y, plus the matching difference
    on the other side, is <=0. For the y direction use y-x and <0.
    """
    low = min(c)
    def arrange(rows):
        return sorted((pair[axis],pair[axis]-pair[1-axis],pair[2]) for pair in rows)
    aa,bb = arrange(first),arrange(second)
    if aa[0][0]+bb[0][0]+low>0:
        return (0,0,0)
    guard()
    cap = -aa[0][0]-bb[0][0]-low
    ensure(0<=cap<70000,"conditional score width")
    aa = [x for x in aa if x[0]<=-bb[0][0]-low]
    bb = [x for x in bb if x[0]<=-aa[0][0]-low]
    if len(aa)<len(bb):
        aa,bb = bb,aa
    cond = sorted((x-low,m) for x,m in c.items() if x-low<=cap)
    closed = tied = work = 0
    if mode=="direct" or mode=="auto" and len(aa)<=5*len(cond):
        # Direct summation is cheaper for small supports. Store the closed
        # CDF and its point mass separately, in the original score units.
        masses = [0]*(cap+1)
        for k,m in cond:
            masses[k] = m
        prefix = masses.copy()
        for i in range(1,len(prefix)):
            prefix[i] += prefix[i-1]
        for i,(x,delta,ma) in enumerate(aa):
            if i%1024==0:
                guard()
            upper = -low-x
            hits = atoms = 0
            for u,du,mb in bb:
                if u>upper:
                    break
                work += 1
                if work%65536==0:
                    guard()
                if delta+du<=-axis:
                    hits += mb*prefix[upper-u]
                    atoms += mb*masses[upper-u]
            closed += ma*hits
            tied += ma*atoms
    else:
        # Sweep in the score-difference coordinate. Insert each B+C sum
        # once. A Fenwick tree then supplies the matching CDF at A's score.
        offset = low+bb[0][0]
        aa.sort(key=lambda row:-row[1])
        bb.sort(key=lambda row:row[1])
        tree = [0]*(cap+2)
        atoms = [0]*(cap+2)
        at = 0
        for i,(x,delta,ma) in enumerate(aa):
            if i%4096==0:
                guard()
            while at<len(bb) and bb[at][1]<=-delta-axis:
                u,_,mb = bb[at]
                start = low+u-offset+1
                for t,m in cond:
                    j = t+start
                    if j>cap+1:
                        break
                    work += 1
                    if work%8192==0:
                        guard()
                    w = m*mb
                    atoms[j] += w
                    while j<=cap+1:
                        tree[j] += w
                        j += j&-j
                at += 1
            j = -x-offset+1
            tied += ma*atoms[j]
            total = 0
            while j>0:
                total += tree[j]
                j -= j&-j
            closed += ma*total
    ensure(0<=tied<=closed,"bad sign boundary")
    return closed-tied,closed,work


def combine(aa,bb,c,guard,mode="auto"):
    if not aa or not bb:
        return (0,0,0)
    first = contract(aa,minima(bb),min(c))
    second = contract(bb,minima(aa),min(c))
    if not first or not second:
        return (0,0,0)
    values = (direction(first,second,c,axis,guard,mode) for axis in (0,1))
    return tuple(map(sum,zip(*values,strict=True)))


def formula(parts,guard,mode):
    """Literal length triples on small fixtures. No further pruning."""
    first,second,rest = parts
    n = len(first)-1
    result = [0,0]
    for a in range(n+1):
        for b in range(n+1-a):
            weight = comb(n,a)*comb(n-a,b)
            neg,closed,_ = combine(first[a],second[b],rest[n-a-b],guard,mode)
            result[0] += neg*weight
            result[1] += closed*weight
    return result


def b_chunks(rows,k,n,minimum,guard,limit=32000):
    """Assign multiplicities of B letters at fixed k, in bounded pieces.

    A duplicate score is safe inside a piece and across pieces. Each mass
    enters exactly one summand. Absent completions count as discarded only
    if both columns are above zero even with the most favorable suffix.
    """
    ensure(0<=k<=n<=36 and 1<=limit<=32000 and 1<=len(rows)<=7 and
           all(x==y and min(x,z)>=minimum for x,y,z in rows),"B shape")
    keys = sorted(((x,z) for x,_,z in rows),key=min,reverse=True)
    cut = -(n-k)*minimum
    remaining = [minima(keys[j:]) for j in range(len(keys))]
    discarded = kept = visits = 0
    cache = {}

    def visit(j,left,p,q,w):
        nonlocal discarded,kept,visits
        visits += 1
        if visits%2048==0:
            guard()
        u,v = remaining[j]
        if min(p+left*u,q+left*v)>cut:
            discarded += w*len(keys[j:])**left
            return
        x,z = keys[j]
        if j+1==len(keys) or left==0:
            key = p+x*left,q+z*left
            cache[key] = cache.get(key,0)+w
            kept += w
            if len(cache)==limit:
                yield cache.copy()
                cache.clear()
            return
        for i in range(left+1):
            yield from visit(j+1,left-i,p+x*i,q+z*i,w*comb(left,i))

    yield from visit(0,k,0,0,1)
    ensure(kept+discarded==len(keys)**k,"B total including discarded suffixes")
    if cache:
        yield cache


class Projection:
    """Independently count every still-feasible score on an unreduced axis."""
    def __init__(self,values,n,minimum):
        self.values = values
        self.minimum = minimum
        self.n = n
        self.k = -1
        self.mass = {0:1}
        ensure(values and min(values)>=minimum,"suffix bound")

    def begin(self,guard):
        self.k += 1
        self.cut = -(self.n-self.k)*self.minimum
        self.read = Counter()
        if self.k:
            next_mass = {}
            # Keep all values, including those already too high. This separate
            # calculation does not depend on partial paths surviving the pruning.
            for j,(u,w) in enumerate(self.mass.items()):
                if j%4096==0:
                    guard()
                for v in self.values:
                    x = u+v
                    next_mass[x] = next_mass.get(x,0)+w
            self.mass = next_mass
        ensure(self.k<=self.n and len(self.mass)<=80000 and
               sum(self.mass.values())==len(self.values)**self.k,"projected word mass")

    def add(self,hist,axis,guard):
        for i,(pair,w) in enumerate(hist.items()):
            if i%4096==4095:
                guard()
            x = pair[axis]
            if x<=self.cut:
                self.read[x] += w

    def check(self):
        expected = {x:y for x,y in self.mass.items() if x<=self.cut}
        ensure(self.read==expected,"a feasible projected score was lost")


def stream(timer,data,n,mode="auto",sizing=False,*,verify=False):
    """Retain the shorter first group, retire its unused lengths, and stream B."""
    left,right,shared = data
    with timer.batch():
        rest = common(shared,n,timer.check)
        baseline = min(min(map(min,left+right)),min(shared))
        ensure(baseline<=0,"need negative support")
    first = []
    kept = 0
    layers = blocks(left,n,baseline,timer.check)
    column = Projection([z for _,_,z in left],n,baseline)
    rawmax = 0
    for a in range(n+1):
        with timer.batch():
            hist,raw,updates = next(layers)
            column.begin(timer.check)
            column.add(hist,1,timer.check)
            column.check()
            rawmax = max(rawmax,raw)
            first.append(hist)
            kept += len(hist)
            ensure(kept<=1450000,"merged histograms would be too large")
            if a%6==0 or a==n:
                print("A",a,"states",raw,"merged",len(hist),"kept",kept,
                      "peak",working_set_peak(),flush=True)
    layers.close()
    del hist
    print("A peak raw",rawmax,"updates",updates,"max combined",kept,flush=True)
    total = sum(map(len,data))**n
    terms = work = checked = chunks = entries = 0
    result = [0,0]
    totals = Counter()
    worst = Counter()
    projections = [Projection([r[j] for r in right],n,baseline) for j in (0,2)]
    for b in range(n+1):
        before = monotonic()
        if b:
            kept -= len(first.pop())
        ensure(len(first)==n-b+1,"stale A length")
        terms += comb(n,b)*len(right)**b*(len(left)+len(shared))**(n-b)
        pieces = b_chunks(right,b,n,baseline,timer.check,1 if verify else 32000)
        with timer.batch():
            for project in projections:
                project.begin(timer.check)
        subtotal = [0,0]
        included = 0
        while True:
            with timer.batch():
                bb = next(pieces,None)
                if bb is not None:
                    ensure(kept+len(bb)<=1450000,"active histograms would be too large")
                    for axis,project in enumerate(projections):
                        project.add(bb,axis,timer.check)
            if bb is None:
                break
            chunks += 1
            entries += len(bb)
            part_mass = sum(bb.values())
            included += part_mass
            for a,aa in enumerate(first):
                c = n-a-b
                with timer.batch():
                    if sizing:
                        cost = size_pair(aa,bb,rest[c],timer.check)
                        totals.update(cost)
                        for key,v in cost.items():
                            worst[key] = max(worst[key],v)
                        continue
                    ways = comb(n,a)*comb(n-a,b)
                    size = len(left)**a*part_mass*len(shared)**c
                    x,y,k = combine(aa,bb,rest[c],timer.check,mode)
                    ensure(0<=x<=y<=size,"impossible number of words")
                    if verify or k and (a+b)%7==0 and len(aa)*len(bb)<500000:
                        for checkmode in ("direct","sweep"):
                            ref = combine(aa,bb,rest[c],timer.check,checkmode)
                            ensure(ref[:2]==(x,y),"conditional CDF disagreement")
                        checked += 1
                    subtotal[0] += ways*x
                    subtotal[1] += ways*y
                    work += k
        ensure(included<=len(right)**b,"extra B words")
        with timer.batch():
            for project in projections:
                project.check()
        for j in (0,1):
            result[j] += subtotal[j]
        print("B",b,"entries so far",entries,"pieces",chunks,
              ("projected "+str(totals["hybrid"])) if sizing else
              ("strict/closed "+str(subtotal)+" work "+str(work)),
              "elapsed",round(monotonic()-before,3),flush=True)
    ensure(terms==total,"partition length weights")
    print("Unpruned marginal projections agree on all",3*(n+1),"retained ranges")
    if sizing:
        print("Work totals",dict(totals),"largest length piece",dict(worst))
    else:
        print("Conditional work",work,"second check on",checked,"length pieces")
    return result


def output(timer,columns,result):
    total = 36**36
    with timer.batch():
        original = Halves(columns[0],timer.check).signs()
    check = []
    for k in (2,3,4):
        with timer.batch():
            check.append(Halves(columns[k],timer.check).signs())
    for j,event in enumerate(("negative","nonpositive")):
        lo = result[j]
        ensure(max(x[j] for x in check)<=lo<=sum(x[j] for x in check),"marginal bounds")
        hi = min(total,lo+original[j])
        print(event,"three-order exact",lo,"total",total,"six-order upper",hi,
              "remaining",hi-lo,"probability bounds",f"{lo/total:.16e}",f"{hi/total:.16e}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--preview",action="store_true")
    parser.add_argument("--minutes",type=float,default=30)
    opt = parser.add_mutually_exclusive_group(required=True)
    opt.add_argument("--pilot",action="store_true")
    opt.add_argument("--size",action="store_true")
    opt.add_argument("--count",action="store_true")
    parser.add_argument("--method",choices=("auto","direct","sweep"),default="auto")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        if args.pilot:
            n = 6
            data = [(-2,2,3),(3,0,1)],[(1,1,-2),(2,2,0)],[-2,0]
            with timer.batch():
                expected = literal(*data,n,timer.check)
                print("Fixture ordered counts",expected)
        else:
            n = 36
            columns,_ = inputs(timer,ROOT/(".work/round6/preview" if args.preview else "report"))
            data = groups(columns)
        result = stream(timer,data,n,args.method,args.size,verify=args.pilot)
        if args.count:
            output(timer,columns,result)
        if args.pilot:
            ensure(result==expected,"literal ordered fixture")
            print("Streamed one-key pieces match all direct and sweep counts",result)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
