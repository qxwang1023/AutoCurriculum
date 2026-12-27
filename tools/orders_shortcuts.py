"""Post hoc shortest 6k witnesses with a direct search, plus exact omission addresses."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import prod
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import extension_series, panels, ready
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_early import ARMS, DECISIONS, FRAME, ORDERS
from tools.orders_early_omit import BASE, L, Omission, WEIGHTS, WIDTHS, combine, plus
from tools.orders_reference import Archive, ensure, play

SCALE = 9*prod(w-1 for w in WIDTHS)


def advance(point, move, t):
    h,v,f = point
    v += move-1
    h += v
    f -= move
    ensure(0 <= move <= 2 and f >= 0, "illegal witness thrust")
    if h <= 0:
        return None,v >= -1
    if h>40 or t==24:
        return None,False
    return (h,v,f),None


def choices(origin, mask, j):
    f = min(origin[2],2)
    m = mask(*origin)
    ensure(type(m) is int and 0 <= m < 2**(f+1), "invalid row")
    return DECISIONS[0][f][m],DECISIONS[j][f][m]


def scheduled(origin, mask, j, path):
    """Validate a possibly non-prefix list of actual actions and return the outcome."""
    point = tuple(origin)
    selected = dict(path)
    ensure(len(selected)==len(path) and tuple(sorted(selected.items()))==path, "invalid tick list")
    for t in range(1,25):
        a,b = choices(point,mask,j)
        if t in selected:
            ensure(b==selected.pop(t) and b!=a, "override unavailable on reached state")
            a = b
        point,result = advance(point,a,t)
        if point is None:
            ensure(not selected, "unused witness")
            return result
    raise AssertionError("missing terminal")


def shortest(origin, mask, j, target, ceiling, guard):
    """Try both action choices along each path, pruning only by incumbent length."""
    stack = [(1,tuple(origin),())]
    best = None
    work = 0
    while stack:
        t,point,path = stack.pop()
        work += 1
        if work%512==0:
            guard()
        a,b = choices(point,mask,j)
        for act in ((a,) if a==b or len(path)>=ceiling else (b,a)):
            trace = path if act==a else path+((t,b),)
            if len(trace)>ceiling:
                continue
            dest,result = advance(point,act,t)
            if dest is not None:
                stack.append((t+1,dest,trace))
            elif result==target and (best is None or (len(trace),trace)<(len(best),best)):
                best = trace
                ceiling = len(best)
    ensure(best is not None and scheduled(origin,mask,j,best)==target, "no shortest witness")
    return best,work


def departures(origin, full):
    """Where full priority first changes thrust relative to the local reference."""
    history = []
    f = origin[2]
    for t,(m,a) in enumerate(zip(full[0],full[1],strict=True),1):
        if a!=DECISIONS[0][min(2,f)][m]:
            history.append((t,a))
        f -= a
    return tuple(history)


def scaled(total,delta):
    row = tuple(Fraction(n)*SCALE for n in plus(total,delta))
    ensure(all(x.denominator==1 for x in row), "inexact scaling")
    return tuple(str(int(x)) for x in row)


def rollup(omit,guard,detail):
    """Commit all scaled numerators including zeros. Compare JS rebuilding from launches."""
    totals = combine(omit.partition.values())
    proof = sha256()
    partitions = [(k,tuple(-x for x in v)) for k,v in omit.partition.items()]
    dyads = list(omit.dyads.items())
    for group,items in (("partition",partitions),("dyad",dyads),("launch",sorted(omit.starts.items()))):
        patterns = Counter()
        for key,delta in items:
            if sum(patterns.values())%128==0:
                guard()
            row = scaled(totals,delta)
            signs = "".join("+" if int(n)>0 else "-" if int(n)<0 else "0" for n in row)
            patterns[signs] += 1
            proof.update(canonical([group,key,row]))
            if detail and not ("+" in signs and "-" in signs):
                print("Exception",group,key,signs,"pp",*(f"{int(n)/((35 if group=='partition' else 36)*L*SCALE):+.9f}"
                                                         for n in row))
        print("Omitted",group,len(items),dict(sorted(patterns.items())))
    ensure((len(partitions),len(dyads),len(omit.starts))==(36,360,1782), "omission population")
    return proof.hexdigest()


class Audit:
    def __init__(self):
        self.hist = Counter()
        self.samples = {}
        self.omit = Omission()
        self.proof = sha256()
        self.positions = self.states = self.largest = 0

    def flip(self, guard, j, ref, origin, mask, actual, target):
        changes = departures(origin,actual)
        ensure(changes and scheduled(origin,mask,j,changes)==target, "full changes")
        k = next(i for i in range(1,len(changes)+1) if scheduled(origin,mask,j,changes[:i])==target)
        path,work = shortest(origin,mask,j,target,k,guard)
        self.largest = max(work,self.largest)
        self.states += work
        n = len(path)
        ensure(0<n<=k and path[0][0]>=changes[0][0],"incorrect shortest route")
        late = path[0][0]>changes[0][0]
        self.hist[j,k,n,late,target] += 1
        name,index,b,i,arm,seed = ref
        self.proof.update(canonical([name,ARMS[arm],seed,b+1,i,origin,j,int(target),k,path]))
        data = (ref,tuple(origin),changes[:k],path)
        if (j,n,target) not in self.samples or ref<self.samples[j,n,target][0]:
            self.samples[j,n,target] = data
        if j in (2,3) and k==3:
            print("Third mark",ORDERS[j],"landing",int(target),data,flush=True)
        if k>=4:
            print("Later mark",ORDERS[j],"landing",int(target),data,flush=True)

    def scan(self,timer,source,name,curves,pilot):
        before = monotonic()
        with timer.batch():
            seeds = source.cfg["splits"][name][:2 if pilot else 20]
            students = [BASE for _ in seeds]
            starts = source.starts(name)
            locations = {(b,i):BASE for b,w in enumerate(WIDTHS) for i in range(w)}
            buckets = {arm:[[0]*6 for _ in WIDTHS] for arm in ARMS}
            seen = {arm:[] for arm in ARMS}
        for pair in range(1 if pilot else 10):
            with timer.batch():
                for arm,seed,rows,obs in source.pair(name,pair):
                    if arm not in ARMS:
                        continue
                    seen[arm].append(seed)
                    address = source.keys[arm]
                    which = ARMS.index(arm)
                    index = seeds.index(seed)
                    sign = 1 if which==0 else -1
                    offset = FRAME*355

                    def mask(h,v,f):
                        key = address(h,v,f)
                        return rows[key][FRAME] if key in rows else 0

                    for b,group in enumerate(starts):
                        for i,origin in enumerate(group):
                            if i%32==0:
                                timer.check()
                            results = [play(origin,rows,address,FRAME,moves) for moves in DECISIONS]
                            values = tuple(int(x[3]=="soft") for x in results)
                            ensure(str(values[0])==obs[0][offset], "baseline result")
                            for j,v in enumerate(values):
                                buckets[arm][b][j] += v
                                if v!=values[0]:
                                    ref = (name,index,b,i,which,seed)
                                    self.flip(timer.check,j,ref,origin,mask,results[j],bool(v))
                            row = tuple(sign*v for v in values)
                            locations[b,i] = plus(locations[b,i],row)
                            students[index] = plus(students[index],tuple(WEIGHTS[b]*x for x in row))
                            offset += 1
                            self.positions += 1
                    ensure(offset==(FRAME+1)*355,"incomplete starts")
        with timer.batch():
            ensure(all(v==seeds for v in seen.values()), "paired enrollment")
            if not pilot:
                saved = curves.read(name)["curves"]
                for a in ARMS:
                    ensure(buckets[a]==saved[a][FRAME], "per-order arm and bucket")
                self.omit.put(name,seeds,starts,students,locations)
                checkpoint(ROOT,"python tools/orders_shortcuts.py --detail --minutes 90","1148",
                           "shortest early witnesses "+name,int(name[2:]),36)
            print("pilot" if pilot else "checked",name,"s",round(monotonic()-before,3),
                  "changed",sum(self.hist.values()),"max states",self.largest,flush=True)

    def show(self,guard,detail,pilot):
        print("Positions",self.positions,"flips",sum(self.hist.values()),"states",self.states)
        for j,order in enumerate(ORDERS):
            records = Counter({x[1:]:v for x,v in self.hist.items() if x[0]==j})
            print(order,"by prefix, minimum, later first tick, gains",dict(sorted(records.items())))
            for gain in (False,True):
                costs = Counter()
                for (k,n,late,target),value in records.items():
                    if target==gain:
                        costs[n]+=value
                if costs:
                    print(order,"gain" if gain else "loss",dict(sorted(costs.items())),
                          "first maximum",self.samples[j,max(costs),gain])
        if not pilot:
            ensure(self.positions==511200 and sum(self.hist.values())==12942,"flip coverage")
            print("Shortcuts digest",self.proof.hexdigest(),"omissions",rollup(self.omit,guard,detail))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=90)
    parser.add_argument("--pilot",action="store_true")
    parser.add_argument("--detail",action="store_true")
    a = parser.parse_args()
    timer = ReplayBudget(a.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        panels_ = panels(timer)
        with timer.batch():
            source = Archive(ROOT,"SH")
            curves = extension_series(timer,panels_)
            ready(curves)
            audit = Audit()
        for name in panels_["SH"].splits:
            if not a.pilot or name=="SH01":
                audit.scan(timer,source,name,curves,a.pilot)
        with timer.batch():
            audit.show(timer.check,a.detail,a.pilot)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
