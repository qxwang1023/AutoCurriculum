"""Conditional landing support with priorities synchronized by physical tick."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from fractions import Fraction as Q
from hashlib import sha256
from math import sqrt
from pathlib import Path
from time import monotonic
import sys

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from autocurriculum.codec import canonical
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed, uniform_series
from tools.orders_coupling import access, flow
from tools.orders_decisions import Diagram, ORDERS, SizeLimit, TOTAL, flight
from tools.orders_reference import Archive, ensure, loss
from tools.orders_spread import SH, L, WEIGHTS, arm_scores, read_flexible

DENOM = 36*5*20*L


def switches(ids):
    return [(i+1,ORDERS[x]) for i,x in enumerate(ids) if not i or x!=ids[i-1]]


def trace(origin,read,ids):
    """Direct per-tick lookup first. Reachability is called only on the finished flight."""
    state = origin
    log = []
    for t,j in enumerate(ids,1):
        h,v,f = state
        mask = read(state)
        legal = range(min(f,2)+1)
        offered = [a for a in legal if mask==0 or mask&(1<<a)]
        a = min(offered,key=lambda a:ORDERS[j].index(str(a)))
        log.append([t,state,mask,offered,a])
        v += a-1
        h += v
        state = h,v,f-a
        if h<1 or h>40 or t==24:
            end = ("soft" if v>=-1 else "crash") if h<1 else "escape" if h>40 else "timeout"
            return log,end,loss(origin,[r[-1] for r in log],end)
    raise ValueError("incomplete priority schedule")


def integrated(counts):
    ensure(sum(counts.values())==TOTAL,"probability mass")
    return Q(sum(value*n for value,n in counts.items()),TOTAL)


def cases_with_one_switch():
    for a in range(6):
        yield (a,)*24
        for b in range(6):
            if a!=b:
                for t in range(1,24):
                    yield (a,)*t+(b,)*(24-t)


class Panel:
    def __init__(self,diagram):
        self.d = diagram
        self.parts = defaultdict(list)
        self.counts = Counter()
        self.extra = Counter()
        self.address = sha256()
        self.singles = Counter()
        self.signatures = {}
        self.ticks = set()
        self.examples = []

    def pair(self,label,ref,origin,nodes,readers):
        name,seed,b,i = ref
        a,barm = label.split("-")
        x,y = nodes[a],nodes[barm]
        f,g = readers[a,seed],readers[barm,seed]
        graph = self.d.weighted(((x,2),(y,1)))
        observed = self.d.law(graph)
        p,q,c = flow(origin,f,g,self.d.guard)
        expected = (1-p-q+c,q-c,p-c,c)
        ensure(all(observed[k]==v*TOTAL for k,v in enumerate(expected)), "joint distribution")
        fixed = self.d.fixed(graph)
        self.counts[label]+=1
        new = sorted(set(observed)-set(fixed))
        self.address.update(canonical([label,name,seed,b+1,i,fixed,[str(observed[k]) for k in range(4)]]))
        for key in new:
            self.extra[label]+=1
            order_ids = self.d.first(graph,lambda z:z==key)
            left,right = trace(origin,f,order_ids),trace(origin,g,order_ids)
            ensure(2*int(left[1]=="soft")+int(right[1]=="soft")==key,"separating example")
            fixed_outcomes = [divmod(z,2) for z in fixed]
            ensure((key//2,key%2) not in fixed_outcomes,"existing fixed case")
            row = [label,name,seed,b+1,i,origin,fixed,key,str(Q(observed[key],TOTAL)),
                   switches(order_ids),left,right]
            self.examples.append(row)
            print("Sequence",canonical(row).decode(),flush=True)

    def read_split(self,timer,name,src,archive,records,random,options,pilot):
        before = monotonic()
        with timer.batch():
            seeds = src.splits[name]
            starts = src.starts(name)
            groups = {arm:options.pop((name,arm),{}) for arm in records}
            totals = {arm:arm_scores(name,seeds,starts,rec,random[arm],groups[arm])[0]
                      for arm,rec in records.items()}
            needs = defaultdict(lambda:defaultdict(list))
            terms = {arm:[] for arm in records}
            for arm,rows in groups.items():
                for item,(origin,hits,p) in rows.items():
                    if 0<p<1:
                        ensure(min(hits)==0 and max(hits)==1,"an indicator new to the fresh lottery")
                        needs[seeds.index(item[0])//2][item].append(arm)
                    else:
                        ensure(all(h==p for h in hits),"constant support")
        for dyad in ([0] if pilot else sorted(needs)):
            with timer.batch():
                raw = {(arm,seed):access(rows,archive.keys[arm])
                       for arm,seed,rows,_ in archive.pair(name,dyad) if arm in records}
                for (seed,b,i),members in sorted(needs[dyad].items()):
                    timer.check()
                    origin = starts[b][i]
                    nodes = {}
                    for arm in members:
                        read = raw[arm,seed]
                        point,hits,q = groups[arm][seed,b,i]
                        ensure(origin==point,"physical address")
                        root = flight(self.d,read,origin)
                        ensure(self.d.fixed(root)==hits and integrated(self.d.law(root))==q,
                               "individual priority law")
                        self.ticks.update(self.d.support(root))
                        terms[arm].append((root,WEIGHTS[b]))
                        nodes[arm] = root
                        self.singles[arm] += 1
                    for label in SH:
                        a,barm = label.split("-")
                        if a in nodes and barm in nodes:
                            self.pair(label,(name,seed,b,i),origin,nodes,raw)
        with timer.batch():
            if not pilot:
                for label in SH:
                    a,b = label.split("-")
                    first,second = totals[a],totals[b]
                    signed = terms[a]+[(p,-w) for p,w in terms[b]]
                    expected = tuple(x-y for x,y in zip(first.whole,second.whole,strict=True))
                    self.parts[label].append((signed,first.fixed-second.fixed,expected,first.mean-second.mean))
                checkpoint(ROOT,"python tools/orders_sync.py --minutes 75","1148",
                           "synchronized support "+name,int(name[2:]),36)
            print("timed" if pilot else "projected",name,"dyads",1 if pilot else len(needs),
                  "s",round(monotonic()-before,3),"nodes",len(self.d.nodes),
                  "ticks",sorted(self.ticks),flush=True)

    def preflight(self):
        # Absolute cap on allocated decision nodes. The naive product is printed for comparison.
        levels = sorted(self.ticks)
        naive = 6**len(levels)
        print("Preflight ticks",levels,"assignments",naive,"nodes now",len(self.d.nodes),
              "node limit",self.d.limit,"state bound per launch",50000)
        print("Variables",dict(self.singles),"pairs",dict(self.counts),"extra",dict(self.extra))
        print("Joint probabilities",self.address.hexdigest(),"examples",sha256(canonical(self.examples)).hexdigest())
        ensure(len(self.d.nodes)<self.d.limit,"no composition headroom")

    def compose(self,timer,label):
        parts = self.parts[label]
        ensure(len(parts)==36,"full SH panel")
        roots = []
        for terms,base,expected,mean in parts:
            with timer.batch():
                node = self.d.weighted(terms,base)
                ensure(self.d.fixed(node)==expected,"split fixed priorities")
                ensure(integrated(self.d.law(node))==mean,"split synchronized expectation")
                roots.append(node)
        with timer.batch():
            gap = self.d.weighted([(p,1) for p in roots])
            signs = [self.d.transform(p,lambda v:int(v>0)) for p in roots]
            wins = self.d.weighted([(p,1) for p in signs])
            ensure(self.d.fixed(gap)==tuple(sum(row[2][j] for row in parts) for j in range(6)),
                   "total by priority")
            ensure(self.d.fixed(wins)==tuple(sum(row[2][j]>0 for row in parts) for j in range(6)),
                   "fixed win count")
            self.describe(label,"gap",gap,roots,sum(row[3] for row in parts))
            self.describe(label,"wins",wins,signs,None)

    def describe(self,label,metric,p,roots,mean):
        vals = self.d.law(p)
        fixed = self.d.fixed(p)
        original = min(fixed),max(fixed)
        centre = integrated(vals)
        if mean is not None:
            ensure(centre==mean,"synchronized mean mismatch")
        scale = Q(100,DENOM) if metric=="gap" else 1
        spread = sum(Q(n,TOTAL)*(x-centre)**2 for x,n in vals.items())
        print("Result",label,metric,len(vals),"distinct",min(vals),max(vals),
              "scaled",*(f"{float(scale*x):+.9f}" for x in (min(vals),max(vals),centre)),
              "sd",f"{float(scale)*sqrt(float(spread)):.9f}","fixed",fixed,"ticks",sorted(self.d.support(p)))
        if metric=="gap":
            masses = [sum(n for x,n in vals.items() if (x>0)-(x<0)==s) for s in (1,0,-1)]
            print("Sign probabilities",label,*(str(Q(n,TOTAL)) for n in masses))
        else:
            print("Win count mass",label,{x:str(Q(n,TOTAL)) for x,n in sorted(vals.items())})
        ident = sha256(canonical([[x,str(n)] for x,n in sorted(vals.items())])).hexdigest()
        print("Distribution",label,metric,ident)
        self.signatures[label,metric] = ident
        for side,low in (("minimum",True),("maximum",False)):
            goal = min(vals) if low else max(vals)
            first = self.d.first(p,lambda x:x==goal,switches=False)
            outside = self.d.first(p,lambda x:x<original[0] if low else x>original[1])
            for desc,s in (("first",first),("beyond fixed",outside)):
                if s is None:
                    print(label,metric,side,desc,"none")
                else:
                    result = self.d.evaluate(p,s)
                    ensure(sum(self.d.evaluate(r,s) for r in roots)==result,"extreme split sums")
                    print(label,metric,side,desc,"score",result,"priorities",switches(s))

    def limited(self,timer,label):
        """Exhaust exactly the constant and single-change schedules if the full graph is too large."""
        parts = self.parts[label]
        ensure(len(parts)==36,"incomplete restricted check")
        roots = {p for terms,*_ in parts for p,_ in terms}
        gaps,wins = [],[]
        for row in cases_with_one_switch():
            with timer.batch():
                values = {p:self.d.evaluate(p,row) for p in roots}
                splits = [base+sum(w*values[p] for p,w in terms) for terms,base,_,_ in parts]
                gaps.append((sum(splits),row))
                wins.append((sum(x>0 for x in splits),row))
        ensure(len(gaps)==696 and len({s for _,s in gaps})==696,"restricted coverage")
        for metric,values in (("gap",gaps),("wins",wins)):
            print("Restricted",label,metric,"only 696 priorities",min(values),max(values))


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--pilot",action="store_true")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--minutes",type=float,default=75)
    p.add_argument("--size",action="store_true",help="Only build the individual decisions")
    args = p.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        source = panels(timer)
        with timer.batch():
            archive = Archive(ROOT,"SH")
            saved = replayed(timer,source)
            laws = uniform_series(timer,source)
            ready(saved)
            ready(laws)
            audit = Panel(Diagram(timer.check))
        path = ROOT/(".work/round6/preview" if args.preview else "report")
        options = read_flexible(timer,path)
        for name in source["SH"].splits:
            if args.pilot and name!="SH01":
                continue
            with timer.batch():
                records = saved.read(name)
                probabilities = laws.read(name)["arms"]
            audit.read_split(timer,name,source["SH"],archive,records,probabilities,options,args.pilot)
        with timer.batch():
            audit.preflight()
        if not args.size and not args.pilot:
            for label in SH:
                try:
                    audit.compose(timer,label)
                except SizeLimit as exc:
                    print("Size bound reached",label,str(exc))
                    audit.limited(timer,label)
            with timer.batch():
                print("Composed nodes",len(audit.d.nodes))
                if len(audit.signatures)==8:
                    keys = sorted((a,b,h) for (a,b),h in audit.signatures.items())
                    print("All distributions",sha256(canonical(keys)).hexdigest())
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
