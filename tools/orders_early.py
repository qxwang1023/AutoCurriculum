"""Two prefix clocks and paired sensitivity of the observed SH step-6,000 crossing."""
from argparse import ArgumentParser
from base64 import b85decode
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from time import monotonic
import sys

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import extension_series, history_series, panels, ready
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_early_omit import BASE, L, Omission, WEIGHTS, WIDTHS, combine, plus
from tools.orders_reference import Archive, actions, ensure, loss, play

FRAME = 3
ARMS = ("live","peer")
ORDERS = ("012","021","102","120","201","210")
DECISIONS = tuple(actions("both",o) for o in ORDERS)
ENDS = ("soft","crash","escape","timeout")
CAPS = range(25)


def replay_cut(start,lookup,order,until):
    """Scan eligible actions directly for every tick. No trajectory reuse."""
    h,v,f = start
    for t in range(1,25):
        m = lookup(h,v,f)
        legal = (2<<min(2,f))-1
        ensure(type(m) is int and 0 <= m <= legal, "illegal stored mask")
        allowed = m or legal
        for a in order if t<=until else (0,1,2):
            if (1<<a)&allowed:
                break
        f -= a
        v += a-1
        h += v
        if h<1:
            return "soft" if v>=-1 else "crash"
        if h>40:
            return "escape"
    return "timeout"


def trace(start,base,full,lookup,j):
    """Check every physical cutoff against marked opportunities on the new path."""
    if full[1]==base[1]:
        ensure(full==base,"changed masks without changed actions")
        return []
    h,v,f = start
    order = tuple(map(int,ORDERS[j]))
    history = []
    code = base[3]
    for index in CAPS:
        value = replay_cut(start,lookup,order,index)
        if index and index<=len(full[1]):
            m = full[0][index-1]
            a = full[1][index-1]
            old = DECISIONS[0][min(2,f)][m]
            ensure(m==lookup(h,v,f),"mark address")
            if old!=a:
                history.append((index,h,v+32,f,m,old,a,ENDS.index(value)))
            else:
                ensure(code==value,"different outcome without locally changed thrust")
            f -= a
            v += a-1
            h += v
        else:
            ensure(code==value,"incorrect initial or terminal cutoff")
        code = value
    ensure(history and code==full[3] and history[-1][-1]==ENDS.index(code), "prefix endpoint")
    ensure(history[0][0]==next(i+1 for i,(x,y) in enumerate(zip(base[1],full[1])) if x!=y),
           "first divergence")
    return history


def change_class(count):
    if count<=1:
        return ("constant","one")[count]
    return "repeated" if count%2 else "temporary"


class Profiles:
    """Store jumps on each clock. First-trigger and marking-row attributions differ."""
    def __init__(self):
        self.counts = Counter()
        self.jumps = Counter()
        self.gross = Counter()
        self.first = Counter()
        self.examples = {}
        self.seals = sha256()
        self.deltas = []
        self.omit = Omission()
        self.visits = 0

    def add(self,log,j,ref,history,original,final):
        weight = WEIGHTS[ref[3]]
        who = ref[5]
        signed = -weight if who else weight
        total = 0
        previous = original
        for ordinal,mark in enumerate(history,1):
            tick,_,_,_,mask,_,_,terminal = mark
            hit = int(terminal==0)
            jump = hit-previous
            previous = hit
            total += bool(jump)
            self.counts[j,"marks"]+=1
            if not jump:
                continue
            for mode,pos in (("tick",tick),("mark",ordinal)):
                log[mode,j,pos] += signed*jump
                self.jumps[mode,j,pos,who,jump,bool(mask)] += weight
                self.gross[mode,j,pos,who,jump] += 1
        ensure(previous==final,"wrong final prefix")
        group = change_class(total)
        self.counts[j,group] += 1
        self.counts[j,"departures"] += bool(history)
        if history and not history[0][4]:
            self.first[ref[1],j] += signed*(final-original)
        if total>=2:
            rank = (j,*ref[1:6])
            if group not in self.examples or rank<self.examples[group][0]:
                self.examples[group] = rank,ref,original,history

    def paths(self,origin,rows,key,lookup,reference,oldbit,local,digest):
        flights = [play(origin,rows,key,FRAME,table) for table in DECISIONS]
        base = flights[0]
        hits = tuple(int(row[3]=="soft") for row in flights)
        ensure(hits[0]==oldbit,"original 012 flag")
        body = bytearray()
        for j,item in enumerate(flights):
            marks = trace(origin,base,item,lookup,j)
            lost = loss(origin,item[1],item[3]) or 0
            body.extend((ENDS.index(item[3]),lost,len(marks)))
            for r in marks:
                body.extend(r)
            self.add(local,j,reference,marks,hits[0],hits[j])
        digest.update(body)
        self.visits += 1
        return hits

    def calculate(self,timer,archive,name,curves,mechanisms,pilot):
        before = monotonic()
        with timer.batch():
            seeds = archive.cfg["splits"][name][:2 if pilot else 20]
            seen = {a:[] for a in ARMS}
            starts = archive.starts(name)
            students = [BASE]*len(seeds)
            locations = {(b,i):BASE for b,width in enumerate(WIDTHS) for i in range(width)}
            buckets = {a:[[0]*6 for _ in WIDTHS] for a in ARMS}
            digest = sha256()
            local = Counter()
        for dyad in range(1 if pilot else 10):
            with timer.batch():
                for arm,seed,rows,obs in archive.pair(name,dyad):
                    if arm not in ARMS:
                        continue
                    who = ARMS.index(arm)
                    index = seeds.index(seed)
                    ensure(index//2==dyad,"incorrect pair")
                    seen[arm].append(seed)
                    digest.update(canonical([name,arm,seed]))
                    key = archive.keys[arm]
                    @lru_cache(maxsize=50000)
                    def lookup(h,v,f):
                        address = key(h,v,f)
                        if address not in rows:
                            return 0
                        series = rows[address]
                        ensure(len(series)==21 and series[-1]>0, "incomplete row history")
                        return series[FRAME]
                    stream = obs[0]
                    ensure(len(stream)==21*355 and not set(stream)-{"0","1"},"original coverage")
                    start = FRAME*355
                    for b,bucket in enumerate(starts):
                        for i,point in enumerate(bucket):
                            if not i%32:
                                timer.check()
                            ref = (seed,name,index,b,i,who,point)
                            result = self.paths(point,rows,key,lookup,ref,int(stream[start]),local,digest)
                            start += 1
                            delta = tuple((-1 if who else 1)*x for x in result)
                            locations[b,i] = plus(locations[b,i],delta)
                            students[index] = plus(students[index],tuple(WEIGHTS[b]*x for x in delta))
                            for j,v in enumerate(result):
                                buckets[arm][b][j] += v
                    lookup.cache_clear()
                    ensure(start==(FRAME+1)*355,"start count")
        with timer.batch():
            ensure(all(v==seeds for v in seen.values()),"paired enrollment")
            if not pilot:
                current = curves.read(name)["curves"]
                for a in ARMS:
                    ensure(buckets[a]==current[a][FRAME],"six checkpoint totals")
                raw = b85decode(mechanisms.read(name)["terms"])
                ensure(len(raw)==2000,"mechanism history size")
                self.omit.put(name,seeds,starts,students,locations)
                values = self.omit.partition[name]
                info = {}
                for j in range(6):
                    for mode in ("tick","mark"):
                        series = list(accumulate([values[0]]+[local[mode,j,k] for k in range(1,25)]))
                        ensure(series[-1]==values[j],"signed endpoint difference")
                        info[mode,j] = series
                    if j>0:
                        offset = 5*((FRAME-1)*20 + (j-1)*4 + 2)
                        expected = [int.from_bytes(raw[i:i+5],"big",signed=True)
                                    for i in (offset,offset+5)]
                        ensure([self.first[name,j],local["mark",j,1]]==expected,"first choice terms")
                self.deltas.append(info)
                self.seals.update(digest.digest())
                checkpoint(ROOT,"python tools/orders_early.py --minutes 90","1148",
                           "two prefix clocks "+name,int(name[2:]),36)
            print("timing" if pilot else "checked",name,"s",round(monotonic()-before,3),
                  "digest",digest.hexdigest(),flush=True)

    def show(self,guard,detail):
        total = self.omit.summary(guard)
        ensure(len(self.deltas)==36 and self.visits==36*20*355*2, "early positions")
        for j,o in enumerate(ORDERS):
            guard()
            classes = ("constant","one","temporary","repeated")
            freq = [self.counts[j,k] for k in classes]
            ensure(sum(freq)==self.visits and sum(freq[1:])<=self.counts[j,"departures"],
                   "missing early changes")
            print(o,"total positions",self.visits,"departures",self.counts[j,"departures"],
                  "marks",self.counts[j,"marks"],"constant one temporary repeated",*freq)
            for mode in ("tick","mark"):
                previous = total[0]
                positives, crosses, signs = [], [], []
                counts = Counter()
                terms = Counter()
                for index in CAPS:
                    values = [item[mode,j][index] for item in self.deltas]
                    current = sum(values)
                    flips = [self.gross[mode,j,index,who,d]
                             for who in (0,1) for d in (1,-1)]
                    changes = [sum((1 if not who else -1)*d*self.jumps[mode,j,index,who,d,tied]
                                   for who in (0,1) for d in (1,-1)) for tied in (False,True)]
                    ensure(previous+sum(changes)==current,"tick versus row decomposition")
                    counts.update(dict(enumerate(flips)))
                    terms.update(dict(enumerate(changes)))
                    if current>0:
                        positives.append(index)
                    if (previous>0)!=(current>0):
                        crosses.append(index)
                    split = [sum(v>0 for v in values),values.count(0),sum(v<0 for v in values)]
                    if detail or (previous>0)!=(current>0):
                        print(o,mode,index,"net",current,"pp",f"{current/(36*L):+.9f}","signs",
                              *split,"A+ A- B+ B-",*flips,"marked empty tied units",*changes)
                    previous = current
                    signs.append("+" if current>0 else "-" if current<0 else "0")
                ensure(previous==total[j] and sum(terms.values())==total[j]-total[0],"gap change")
                print(o,mode,"sign sequence","".join(signs),"first positive",
                      positives[0] if positives else "none","crossings",crosses,"gross",
                      *(counts[k] for k in range(4)),"marked pp",
                      *(f"{terms[k]/(36*L):+.9f}" for k in range(2)))
                if mode=="tick":
                    elapsed_counts,elapsed_terms = counts,terms
                else:
                    ensure(elapsed_counts==counts and elapsed_terms==terms, "two clock totals")
        for category in ("temporary","repeated"):
            if category in self.examples:
                rank,ref,old,steps = self.examples[category]
                print("example",category,ORDERS[rank[0]],ref,old,steps)
            else:
                print("no example",category)
        curves = [[sum(v[mode,j][t] for v in self.deltas) for t in CAPS]
                  for mode in ("tick","mark") for j in range(6)]
        print("Early digest",self.seals.hexdigest(),"profiles",sha256(canonical(curves)).hexdigest())


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--pilot",action="store_true")
    p.add_argument("--detail",action="store_true")
    p.add_argument("--minutes",type=float,default=90)
    args = p.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        source = panels(timer)
        with timer.batch():
            archive = Archive(ROOT,"SH")
            curves = extension_series(timer,source)
            mechanisms = history_series(timer,source)
            ready(curves)
            ready(mechanisms)
            summary = Profiles()
        for name in source["SH"].splits:
            if args.pilot and name!="SH01":
                continue
            summary.calculate(timer,archive,name,curves,mechanisms,args.pilot)
        if not args.pilot:
            with timer.batch():
                summary.show(timer.check,args.detail)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
