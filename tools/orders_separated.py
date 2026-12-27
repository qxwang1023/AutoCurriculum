"""Post hoc SH and SC grid with separate persistent missing and tie priorities."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from autocurriculum.codec import canonical,read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels,ready,replayed
from autocurriculum.runtime import exclusive,working_set_peak
from tools.orders_coupling import access
from tools.orders_reference import Archive,ensure
from tools.orders_spread import L,SC,SH,WEIGHTS,WIDTHS
from tools.orders_verify import PRIORITIES as ORDERS,FOCUS,NAMES

CELLS = tuple((e,t) for e in ORDERS for t in ORDERS)
FULL = (1<<36)-1
DIAGONAL = sum(1<<(7*j) for j in range(6))
EMBEDDED = (0,)+tuple(range(6,36,6))+tuple(range(1,6))+tuple(range(7,36,7))
BASE = sum(1<<j for j in EMBEDDED)
SCALE = 20*5*L


def routes(limit,mask):
    """Partition 36 cells by the thrust they take at a single decision."""
    ensure(type(limit) is int and 0<=limit<=2 and type(mask) is int and
           0<=mask<2<<(limit),"invalid mask or fuel")
    routes = Counter()
    for j,(e,t) in enumerate(CELLS):
        a = next(int(x) for x in (t if mask else e)
                 if int(x)<=limit and (not mask or mask&(1<<int(x))))
        routes[a] |= 1<<j
    ensure(sum(routes.values())==FULL,"incomplete priority routing")
    return tuple(sorted(routes.items()))


BRANCH = {(k,m):routes(k,m) for k in range(3) for m in range(2<<k)}


def outcomes(origin,read):
    """Follow all nonempty, disjoint priority sets through the policy."""
    active = [(*origin,24,FULL)]
    landed = done = 0
    while active:
        h,v,f,left,options = active.pop()
        mask = read((h,v,f))
        ensure(type(mask) is int and (min(f,2),mask) in BRANCH,"unreadable decision")
        for a,cells in BRANCH[min(f,2),mask]:
            chosen = options&cells
            if not chosen:
                continue
            w = v-1+a
            y = h+w
            if y<=0 or y>40 or left==1:
                ensure(not (done&chosen),"order counted twice")
                done |= chosen
                if y<=0 and w>=-1:
                    landed |= chosen
            else:
                active.append((y,w,f-a,left-1,chosen))
    ensure(done==FULL,"incomplete priority set")
    return landed


def expand(misses):
    ensure(type(misses) is int and 0<=misses<1<<16,"bad reference flags")
    return sum(1<<bit for j,bit in enumerate(EMBEDDED) if misses>>j&1)


def vector(bits):
    return tuple((bits>>j)&1 for j in range(36))


def outsider(bits):
    """Does a binary result require leaving the six joint orders?"""
    return bits not in (0,FULL) and (bits&DIAGONAL) in (0,DIAGONAL)


def novel(a,b):
    """New ordered results. Use the same cell for both arms."""
    return tuple((k,g) for k,g in enumerate((FULL^(a|b),b&~a,a&~b,a&b))
                 if g and not (g&DIAGONAL))


def totals(hist):
    return [sum(w for bits,w in hist.items() if bits>>j&1) for j in range(36)]


def residual(row,j):
    return row[j]-row[j-j%6]-row[j%6]+row[0]


def pp(v,den):
    return f"{float(100*Q(v,den)):+.9f}"


class Grid:
    def __init__(self):
        self.units = {}
        self.proof = []
        self.counts = Counter()
        self.examples = {}
        self.interactions = defaultdict(list)

    def remember(self,key,row):
        self.counts[key] += 1
        self.examples.setdefault(key,row)

    def split(self,timer,archive,name,record,pilot):
        start = monotonic()
        stress = name.startswith("SC")
        with timer.batch():
            pools = archive.starts(name)
            ensure(tuple(map(len,pools))==WIDTHS,"bucket positions")
            seeds = archive.cfg["splits"][name]
            slots = [(5,pools[4].index(list(o)),o,1) for o in FOCUS] if stress else [
                (b+1,i,tuple(o),WEIGHTS[b]) for b,x in enumerate(pools) for i,o in enumerate(x)]
            ensure(len(seeds)==(6 if stress else 20),"wrong seeds")
            missing = {arm:dict(r["misses"]) for arm,r in record.items()}
            groups = defaultdict(Counter)
        for d in range(1 if pilot else len(seeds)//2):
            with timer.batch():
                pair = {}
                for arm,seed,rows,_ in archive.pair(name,d):
                    if arm not in missing:
                        continue
                    read = access(rows,archive.keys[arm])
                    bits = []
                    proof = bytearray()
                    offset = seeds.index(seed)*len(slots)
                    for q,(b,i,s,w) in enumerate(slots):
                        if not q%32:
                            timer.check()
                        mask = outcomes(s,read)
                        ensure((mask^FULL)&BASE==expand(missing[arm].get(offset+q,0)),
                               f"embedded result {name} {arm} {seed} {q}")
                        bits.append(mask)
                        proof.extend(mask.to_bytes(5,"little"))
                        if outsider(mask):
                            self.remember((name[:2],"single",arm),[name,arm,seed,b,i,s,str(mask)])
                        if not stress:
                            groups[arm,"landing"][mask] += w
                            if arm in ("live","peer") and mask not in (0,FULL):
                                row = vector(mask)
                                for j in range(36):
                                    r = residual(row,j)
                                    if r:
                                        self.interactions[j].append([name,arm,seed,b,i,s,r,w])
                    if stress:
                        sure = all(read(origin) in (1,2,4) for origin in FOCUS)
                        both = bits[0]&bits[1]
                        for metric,mask in zip(SC,[*bits,both,both if sure else 0],strict=True):
                            groups[arm,metric][mask] += 1
                    self.proof.append([name,arm,seed,sha256(proof).hexdigest()])
                    pair[arm,seed] = bits
                    self.counts["starts"] += len(slots)
                for seed in seeds[2*d:2*d+2]:
                    for label in (("joint-live",) if stress else SH):
                        a,b = label.split("-")
                        for q,(x,y) in enumerate(zip(pair[a,seed],pair[b,seed],strict=True)):
                            if x in (0,FULL) and y in (0,FULL):
                                continue
                            more = novel(x,y)
                            if more:
                                self.remember((name[:2],"pair",label),
                                     [name,label,seed,slots[q][:3],str(x),str(y),more])
                                self.counts[name[:2],"new pair states",label] += len(more)
                    timer.check()
        with timer.batch():
            if not pilot:
                for key,hist in groups.items():
                    ensure(sum(hist.values())==(6 if stress else SCALE),"incomplete split")
                    self.units[(name,)+key] = totals(hist)
            print("timed" if pilot else "checked",name,"s",round(monotonic()-start,3),flush=True)

    def contrast(self,a,b,metric,names,reference,detail):
        label = a+"-"+b
        stress = metric!="landing"
        den = 96 if stress else 36*SCALE
        x = [self.units[n,a,metric] for n in names]
        y = [self.units[n,b,metric] for n in names]
        sums = [list(map(sum,zip(*rows))) for rows in (x,y)]
        gap = [u-v for u,v in zip(*sums,strict=True)]
        wins = [sum(u[j]>v[j] for u,v in zip(x,y,strict=True)) for j in range(36)]
        diagonal = gap[::7]
        uniform = Q(sum(gap),36*den)
        common = Q(sum(diagonal),6*den)
        ensure(common==Q(reference["global_mean"]),"wrong diagonal")
        r = [residual(gap,j) for j in range(36)]
        if stress:
            print(metric,"SC A then B",sums)
        if label=="live-peer":
            for j in range(36):
                ensure(sum((1 if arm=="live" else -1)*v*w for _,arm,_,_,_,_,v,w
                           in self.interactions[j])==r[j],"launch-level residual")
                if gap[j]==min(gap):
                    print("Primary minimum residuals",CELLS[j],self.interactions[j])
        print(label,metric,"pp",pp(min(gap),den),pp(max(gap),den),
              "wins",min(wins),max(wins),"negative",sum(v<0 for v in gap),
              "ties",gap.count(0),"outside",sum(v<min(diagonal) or v>max(diagonal) for v in gap),
              "interaction",pp(min(r),den),pp(max(r),den),"nonzero",36-r.count(0))
        for mode,edge in (("min",min),("max",max)):
            print(mode,"pairs",["/".join(CELLS[j]) for j,v in enumerate(gap) if v==edge(gap)])
        print("means common separate fresh",pp(common,1),pp(uniform,1),pp(Q(reference["delta"]),1),
              "separate exact",str(uniform))
        if detail:
            for i in range(0,36,6):
                print(label,metric,"empty",ORDERS[i//6]," ".join(
                    pp(gap[j],den)+"/"+str(wins[j]) for j in range(i,i+6)))

    def check_exports(self,folder,guard):
        seen = set()
        with (folder/"orders_splits.csv").open(encoding="utf-8-sig",newline="") as f:
            for i,row in enumerate(csv.DictReader(f)):
                if i%256==0:
                    guard()
                k = ORDERS.index(row["order"])
                j = {"empty":6*k,"tie":k,"both":7*k}[row["scope"]]
                name = row["split"]
                key = (name,row["A"],row["B"],row["metric"],row["scope"],k)
                ensure(key not in seen and row["panel"]==name[:2],"duplicate split or panel")
                seen.add(key)
                a,b = [self.units[name,row[s],row["metric"]][j] for s in ("A","B")]
                ensure([a,b,a-b,6 if name.startswith("SC") else SCALE]==
                       [int(row[k]) for k in ("A_units","B_units","delta_units","denominator")],
                       "embedded assignments disagree with split export")
        ensure(len(seen)==(36*4+16*4)*18,"missing exported assignments")
        print("Exact split rows checked",len(seen))

    def report(self,book,detail):
        ensure(self.counts["starts"]==1278384 and len(self.proof)==3792,"coverage")
        print("36 cells per position",self.counts["starts"]*36,
              "digest",sha256(canonical(sorted(self.proof))).hexdigest())
        print("Novel positions",dict(self.counts))
        for k,v in sorted(self.examples.items()):
            print("Example",k,v)
        for label in SH:
            self.contrast(*label.split("-"),"landing",NAMES[16:],book["SH"][label],detail)
        for metric in SC:
            self.contrast("joint","live",metric,NAMES[:16],book["SC"][metric],detail)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=40)
    parser.add_argument("--preview",action="store_true")
    parser.add_argument("--pilot",action="store_true")
    parser.add_argument("--detail",action="store_true")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    grid = Grid()
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            series = replayed(timer,sources)
            ready(series)
            archived = {k:Archive(ROOT,k) for k in sources}
        for name in (["SC01","SH01"] if args.pilot else NAMES):
            with timer.batch():
                data = series.read(name)
            grid.split(timer,archived[name[:2]],name,data,args.pilot)
        if not args.pilot:
            with timer.batch():
                folder = ROOT/(".work/round6/preview" if args.preview else "report")
                grid.check_exports(folder,timer.check)
                grid.report(read_json(folder/"orders.json")["uniform"],args.detail)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
