"""Check the 27-win counts by a four-category identity and re-read the joint tables."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
from math import factorial, lcm, prod
import os
from pathlib import Path
from random import Random
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from autocurriculum.orders.analysis import MODULES
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, replayed, ready
from autocurriculum.orders.evidence import Series
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure
from tools.orders_win_counts import recurrence

SIZES = (107,89,71,53,35)
BASE = lcm(*SIZES)
DEN = BASE*5*20*36
SLOTS = tuple(BASE//w for w in SIZES for i in range(w))
RULES = ("012","021","102","120","201","210")
BOTH = (0,11,12,13,14,15)
FAMILIES = {"live-peer":4,"joint-live":2}


def indicators(scores):
    """0 for common wins, 1 for first-pair-only relative to last, 2 for the reverse."""
    codes = []
    for row in scores:
        x = tuple(int(v>0) for v in row)
        ensure(len(x)==6 and x[0]==x[1] and x[4]==x[5],"outer two columns")
        ensure(all(v>=x[4] for v in x[2:4]),"intermediate win count can fall below 201")
        ensure(all(x) or x[0]!=x[4] or not any(x),"unexpected partial row")
        codes.append(0 if all(x) else 1 if x[0] else 2 if x[4] else 3)
    return codes


def short_law(categories,guard):
    n = len(categories)
    ensure(1<=n<=36,"unbounded category sample")
    groups = tuple(categories.count(k) for k in range(4))
    ensure(sum(groups)==n,"missing category")
    result = Counter()
    f = tuple(map(factorial,range(n+1)))
    visited = 0
    for g in range(n+1):
        guard()
        for a in range(n+1-g):
            for b in range(n+1-g-a):
                visited += 1
                counts = (g,a,b,n-g-a-b)
                p = f[n]//prod(f[t] for t in counts)
                p *= prod(v**t for v,t in zip(groups,counts))
                if p:
                    result[g+min(a,b),g] += p
    ensure(sum(result.values())==n**n and visited==(n+3)*(n+2)*(n+1)//6,"multinomial mass")
    return result,visited


def impacts(law):
    return [sum(w for (least,tied),w in law.items() if pred(least,tied))
            for pred in (lambda m,g:m>=27,lambda m,g:g>=27,lambda m,g:m==27,lambda m,g:m==g)]


def signed_rows(raw,a,b):
    """Rebuild every count solely by the missing-landing mask. No report input."""
    table = []
    for record in raw:
        units = [0]*16
        for arm,weight in ((a,-1),(b,1)):
            seen = set()
            for student_launch,bits in record[arm]["misses"]:
                ensure(student_launch not in seen and 0<=student_launch<7100 and 0<bits<65536,
                       "bad miss address")
                seen.add(student_launch)
                v = weight*SLOTS[student_launch%355]
                while bits:
                    bit = (bits&-bits).bit_length()-1
                    units[bit] += v
                    bits &= bits-1
        for j,k in enumerate(units):
            check = sum(Q(left-right,w) for left,right,w in
                        zip(record[a]["hits"][j],record[b]["hits"][j],SIZES,strict=True))
            ensure(check*BASE==k,"mismatch between masks and arm counts")
        table.append(tuple(units))
    return table


def load(timer):
    source = panels(timer)
    with timer.batch():
        saved = replayed(timer,source)
        ready(saved)
        registered = Series(timer,"analyze",MODULES,["SH-SC"])
        ready(registered)
        proof = registered.read("SH-SC")
        ensure(proof["denominator"]==DEN,"denominator")
        raw = [saved.read(f"SH{i:02d}") for i in range(1,37)]
    with timer.batch():
        return {name:signed_rows(raw,*name.split("-")) for name in FAMILIES},proof


class Draws:
    def __init__(self,table,j):
        self.j = j
        self.rows = [tuple(r[k] for k in (*BOTH,j,5+j)) for r in table]
        self.joint = sha256()
        self.worst = Counter()
        self.solo = Counter()
        self.sets = Counter()
        self.signs = Counter()
        self.large = Counter()
        self.agree = 0
        self.moves = [[] for _ in RULES]

    def add(self,weights):
        vs = [0]*8
        for i,n in weights.items():
            for j,v in enumerate(self.rows[i]):
                vs[j] += n*v
        pair = vs[:6]
        self.joint.update(b"".join(x.to_bytes(8,"big",signed=True) for x in pair))
        least = min(pair)
        self.signs[(least>0)-(least<0)] += 1
        joint = [k for k in range(6) if pair[k]==least]
        self.sets[tuple(joint)] += 1
        self.worst.update(joint)
        if len(joint)==1:
            self.solo.update(joint)
        movement = pair[self.j]-pair[0]
        e,t = vs[6]-pair[0],vs[7]-pair[0]
        comp = (e,t,movement-e-t)
        top = max(abs(v) for v in comp)
        leaders = [k for k in range(3) if abs(comp[k])==top]
        self.large[leaders[0] if len(leaders)==1 else 3] += 1
        self.agree += int(any(comp[k]*movement>0 for k in leaders))
        for j,v in enumerate(pair):
            self.moves[j].append(v-pair[0])

    def report(self,label,proof,notes,timer):
        ensure(self.joint.hexdigest()==proof["joints"][label],"different ordered paired draws")
        def number(x):
            return f"{x:,}"
        def field(x):
            return f"{x*100/DEN:+.6f}".replace("-","−") if x else "0"
        for i,label_id in enumerate(RULES):
            data = sorted(self.moves[i])
            timer.check()
            counts = (sum(v>0 for v in data),data.count(0),sum(v<0 for v in data))
            bounds = "["+", ".join(field(data[j]) for j in (266,63733))+"]"
            row = [label_id,bounds," / ".join(map(str,counts))]
            cells = [v.strip() for v in next(line for line in notes if line.startswith("| "+label_id+" | [")).split("|")]
            start = 2 if label=="live-peer" else 4
            ensure(row==[cells[1],*cells[start:start+2]],"published rank or sign count "+label_id)
        checked = set()
        for row in notes:
            if not row.startswith("| ") or " | [" in row:
                continue
            cells = [c.strip() for c in row.split("|")]
            if len(cells)!=7 or cells[1] not in RULES:
                continue
            j = RULES.index(cells[1])
            ensure(j not in checked,"duplicate order in published minimum table")
            checked.add(j)
            start = 2 if label=="live-peer" else 4
            ensure(cells[start:start+2]==[number(self.solo[j]),number(self.worst[j])],
                   "unique or shared minimum "+label)
        ensure(len(checked)==6,"missing minimum counts")
        if label=="live-peer":
            ensure(self.sets[(4,5)]==8705 and self.signs[1]==64000,"paired teacher minima")
        else:
            ensure([self.signs[s] for s in (1,0,-1)]==[22992,28,40980],"map minima")
        counts = [self.large[i] for i in range(4)]
        text = "\n".join(notes)
        ensure(sum(counts)==64000 and all(number(x) in text for x in counts[:3]+[self.agree]),
               "dominant change quantities")
        ensure(counts[-1]==(150 if label=="live-peer" else 1),"ties for dominant magnitude")
        print(label,"minimum +0-",*[self.signs[s] for s in (1,0,-1)],"components",counts,"agree",self.agree)
        print(label,"minima",[(o,self.solo[i],self.worst[i]) for i,o in enumerate(RULES)])


def sample(timer,table,proof,categories):
    random = Random(2612271148)
    draws = {k:Draws(table[k],j) for k,j in FAMILIES.items()}
    count = Counter()
    checksum = sha256()
    for _ in range(32):
        with timer.batch():
            for i in range(2000):
                if i%128==0:
                    timer.check()
                sampled = random.choices(range(36),k=36)
                checksum.update(bytes(sampled))
                weights = Counter(sampled)
                g,a,b,_ = (sum(weights[j] for j,v in enumerate(categories) if v==k) for k in range(4))
                count[g+min(a,b),g] += 1
                for x in draws.values():
                    x.add(weights)
    with timer.batch():
        ensure(checksum.hexdigest()==proof["bootstrap"]["index_sha256"],"ordered sampling rows")
        doc = (ROOT/"docs/orders-joint-sensitivity.md").read_text(encoding="utf-8").splitlines()
        for k,r in draws.items():
            r.report(k,proof,doc,timer)
        ensure(impacts(count)==[36440,27869,9979,25080],"published empirical counts")
        print("Rechecked 64,000 shared resamples",impacts(count))


def trial(guard):
    rows = [(1,)*6,(0,)*6,(1,1,-1,-1,0,0),(0,0,1,1,1,1),(-1,)*6]
    counts = Counter()
    for selected in product(rows,repeat=len(rows)):
        cols = [sum(v>0 for v in c) for c in zip(*selected)]
        counts[min(cols),sum(min(r)>0 for r in selected)] += 1
    ensure(counts==short_law(indicators(rows),guard)[0],"literal five row check")
    print("Synthetic ordered samples",sum(counts.values()))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pilot",action="store_true")
    parser.add_argument("--minutes",type=float,default=10)
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        if args.pilot:
            with timer.batch():
                trial(timer.check)
        else:
            data,proof = load(timer)
            primary = [tuple(row[j] for j in BOTH) for row in data["live-peer"]]
            with timer.batch():
                classes = indicators(primary)
                print("Reduced categories",[classes.count(j) for j in range(4)])
                for i,(k,row) in enumerate(zip(classes,primary)):
                    if k in (1,2):
                        print(f"SH{i+1:02d}",k,"".join(str(int(v>0)) for v in row))
                dist,visited = short_law(classes,timer.check)
                ensure(len(dist)==361,"joint support")
                print("Compositions",visited,"outcomes",len(dist),"counts",impacts(dist))
                print("Proportions",*(f"{float(Q(n,36**36)):.12f}" for n in impacts(dist)))
                print("Mean",float(Q(sum(k*n for (k,_),n in dist.items()),36**36)))
            with timer.batch():
                masks = [tuple(int(x>0) for x in row) for row in primary]
                ensure(recurrence(masks,timer.check)[0]==dist,"complete six-column count law")
                print("Full six-order recurrence agrees on all",len(dist),"masses")
            sample(timer,data,proof,classes)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
