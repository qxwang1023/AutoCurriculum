"""What is gained or lost by also changing ties after the missing-row change?"""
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

from autocurriculum.codec import canonical
from autocurriculum.evaluation import score
from autocurriculum.multi.failure import diagnose_path
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive,working_set_peak
from autocurriculum.support.evaluate import classify
from tools.orders_legacy_score import (ORDERS, WIDTHS, Original, Preference,
                                        diagnostic, insist)

ARMS = ("live","peer")
STAGES = ("E","C","J")


def departure(model,origin,order,path_e,path_j):
    """Change only the first different tie. All later missing rows still obey order."""
    if path_e==path_j:
        return None
    k = next(i for i,(x,y) in enumerate(zip(path_e,path_j)) if x!=y)
    before = diagnose_path(origin,path_e)
    state = before["trace"][k]["before"]
    mask = model.mask(state)
    insist(classify(mask)=="tie","non-tied first difference")
    allowed = [a for a in range(3) if a<=state[2] and mask>>a&1]
    insist(int(path_e[k])==min(allowed) and
           path_j[k]==next(a for a in order if int(a) in allowed),"incorrect tie choice")
    c,t,lost,_ = diagnostic(Preference(model,"empty",order),origin,(k+1,int(path_j[k])))
    insist(c[:k+1]==path_j[:k+1],"isolated prefix")
    after = diagnose_path(origin,path_j)
    bits = tuple(int(tag=="soft") for tag in (before["outcome"],t,after["outcome"]))
    losses = (before["first_irreversible"],lost,after["first_irreversible"])
    insist(all(bool(x)==(v is None) for x,v in zip(bits,losses,strict=True)),"loss ticks")
    return bits,k+1,state,mask,(path_e,c,path_j),losses


def replay(model,pools,order,guard):
    strings,letters = [],[]
    for scope in ("empty","both"):
        guard()
        paths = []
        flags = score(Preference(model,scope,order),pools,traces=paths)
        strings.append(paths)
        letters.append(flags)
    details = {}
    centre = []
    for b,origins in enumerate(pools):
        flags = []
        for j,s in enumerate(origins):
            start,finish = int(letters[0][b][j]),int(letters[1][b][j])
            record = departure(model,s,order,strings[0][b][j],strings[1][b][j])
            if record:
                row = record[0]
                insist((row[0],row[2])==(start,finish),"legacy paths or outcomes")
                details[b+1,j] = (s,record)
                flags.append(str(row[1]))
            else:
                insist(start==finish,"same path and different outcome")
                flags.append(str(start))
        centre.append("".join(flags))
    return (letters[0],centre,letters[1]),details


def moves(gaps):
    insist(all(len(row)==3 for row in gaps),"three gaps required")
    def sign(x):
        return "+" if x>0 else "-" if x<0 else "0"
    result = Counter("".join(map(sign,row)) for row in gaps)
    for a,b in ((0,1),(1,2),(0,2)):
        net = sum((v[b]>0)-(v[a]>0) for v in gaps)
        gain = sum(n for k,n in result.items() if k[a]!="+" and k[b]=="+")
        loss = sum(n for k,n in result.items() if k[a]=="+" and k[b]!="+")
        insist(net==gain-loss,"unbalanced win transitions")
    return result


def pp(x):
    return f"{float(x):+.9f}"


class Score:
    def __init__(self):
        self.units = 0
        self.results = {}
        self.positions = {}
        self.traffic = defaultdict(Counter)
        self.sums = defaultdict(Q)
        self.digest = sha256()

    def observe(self,name,seeds,pools,inputs,guard):
        for arm,seed,model,old in inputs.dyad(name,seeds):
            if arm not in ARMS:
                continue
            guard()
            for order in ORDERS:
                letters,details = replay(model,pools,order,guard)
                key = name,arm,seed,order
                insist(key not in self.results,"duplicate student")
                lines = tuple("".join(row) for row in letters)
                insist(all(len(x)==355 for x in lines),"wrong launch count")
                if order=="012":
                    insist(not details and all(x==old[0][-355:] for x in lines),"baseline bits")
                self.results[key] = lines
                self.units += len(lines[0])
                self.digest.update(canonical([name,arm,seed,order,lines]))
                for step,groups in enumerate(letters):
                    # Each landing is worth 1/width pp on one 20-person five-bucket split.
                    self.sums[name,arm,order,step]+=sum(
                        Q(x.count("1"),n) for x,n in zip(groups,WIDTHS,strict=True))
                for (b,j),(origin,event) in details.items():
                    self.positions[name,arm,seed,order,b,j] = (origin,event)
                    self.traffic[arm,order][event[0]]+=1
                    self.digest.update(canonical([name,arm,seed,order,b,j,origin,event]))

    def validate(self,inputs,timer):
        from tools.orders_tables import read_record
        signed = defaultdict(Q)
        for (s,a,seed,o,b,j),(origin,event) in self.positions.items():
            bits = event[0]
            for step,x in enumerate(bits):
                signed[s,a,o,step]+=Q(x-bits[0],WIDTHS[b-1])
        for s,seeds in sorted(inputs.config["SH"]["splits"].items()):
            with timer.batch():
                receipt = read_record("replay",s)
                for a in ARMS:
                    misses = dict(receipt[a]["misses"])
                    for i,seed in enumerate(seeds):
                        row = [misses.get(i*355+j,0) for j in range(355)]
                        for k,o in enumerate(ORDERS):
                            timer.check()
                            for step,bit in ((0,k),(2,k+10 if k else 0)):
                                expected = "".join("0" if z>>bit&1 else "1" for z in row)
                                assert_key = s,a,seed,o
                                insist(self.results[assert_key][step]==expected,"E or J bit")
                    for o in ORDERS:
                        for step in (1,2):
                            insist(self.sums[s,a,o,step]-self.sums[s,a,o,0]==signed[s,a,o,step],
                                   "change at unchanged path")
        with timer.batch():
            seen = set()
            with (ROOT/"report/orders_splits.csv").open(encoding="utf-8-sig",newline="") as f:
                for r in csv.DictReader(f):
                    if (r["panel"],r["A"],r["B"])!=("SH","live","peer") or r["scope"]=="tie":
                        continue
                    step = {"both":2,"empty":0}[r["scope"]]
                    s,o = r["split"],r["order"]
                    key = step,s,o
                    insist(key not in seen and s in inputs.config["SH"]["splits"] and
                           o in ORDERS,"invalid split export")
                    seen.add(key)
                    for a,label in zip(ARMS,("A_units","B_units"),strict=True):
                        insist(self.sums[s,a,o,step]==Q(int(r[label])*100,int(r["denominator"])),
                               "gap components")
                    insist(self.gaps(s,o)[step]==Q(100*int(r["delta_units"]),int(r["denominator"])),
                           "exported contrast")
            insist(len(seen)==432 and self.units==36*20*2*6*355,"coverage")
            print("Matched",len(seen),"split rows",2*self.units,"endpoint bits")

    def gaps(self,s,o):
        return tuple(self.sums[s,"live",o,j]-self.sums[s,"peer",o,j] for j in range(3))

    def summarize(self,detail):
        names = sorted({k[0] for k in self.results})
        for o in ORDERS:
            rows = [self.gaps(s,o) for s in names]
            table = moves(rows)
            print("Order",o,"E C J means",*[pp(sum(col)/len(names)) for col in zip(*rows,strict=True)])
            print("Sign paths",sorted(table.items()))
            for arm in ARMS:
                counts = sorted(("".join(map(str,k)),v) for k,v in self.traffic[arm,o].items())
                print("Divergent",arm,sum(self.traffic[arm,o].values()),counts)
            for s,row in zip(names,rows,strict=True):
                if len(set((x>0)-(x<0) for x in row))==1:
                    continue
                print("Boundary",s,*map(pp,row))
                keys = sorted(k for k in self.positions if k[0]==s and k[3]==o)
                diffs = Counter()
                for k in keys:
                    origin,event = self.positions[k]
                    bits = event[0]
                    if len(set(bits))==1:
                        continue
                    diffs[k[1],k[4],origin,bits]+=1
                    if detail:
                        print("Person",k,origin,event)
                print("Changes",s,sorted(diffs.items()))
        print("All E/C/J",self.units,"positions",len(self.positions),"departures",self.digest.hexdigest())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pilot",action="store_true")
    parser.add_argument("--minutes",type=float,default=40)
    parser.add_argument("--detail",action="store_true")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            inputs = Original()
            inputs.sources(timer.check)
            result = Score()
        for name in sorted(inputs.config["SH"]["splits"]):
            tick = monotonic()
            with timer.batch():
                seeds,pools = inputs.starts(name)
            for i in range(0,2 if args.pilot else len(seeds),2):
                with timer.batch():
                    result.observe(name,seeds[i:i+2],pools,inputs,timer.check)
            print("timing only" if args.pilot else "verified input",name,round(monotonic()-tick,3),
                  "s",flush=True)
            if args.pilot:
                break
        with timer.batch():
            print(len(inputs.sources(timer.check)),"original code bindings")
        if not args.pilot:
            result.validate(inputs,timer)
            with timer.batch():
                result.summarize(args.detail)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
