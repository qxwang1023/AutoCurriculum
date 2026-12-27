"""Separate win frequency and magnitude in SH. All quantities below are in pp."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from fractions import Fraction as Q
from pathlib import Path
from statistics import median
from time import monotonic
import sys

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive,working_set_peak
from tools.orders_reference import Archive,ensure
from tools.orders_tables import (MAPPING,ORDERS,PAIRS,SH,TAGS,WIDTHS,counts,get_table,read_record)

FOCUS = ((15,-4,8),(16,-2,7),(14,-3,7))
SH_MAP = ("joint","live")
SH_MAIN = ("live","peer")
J = {"empty":0,"tie":5,"both":10}


def fmt(x):
    return "NA" if x is None else f"{float(x):+.9f}"


def mean(values):
    return sum(values,Q())/len(values) if values else None


def balance(row):
    ensure(row and all(type(v) in (Q,int) for v in row),"expected rational gaps")
    pos = [v for v in row if v>0]
    neg = [v for v in row if v<0]
    n = len(row)
    ensure(sum(pos)+sum(neg)==sum(row),"missing score mass")
    tally = [len(pos),n-len(pos)-len(neg),len(neg)]
    full = mean(row)
    middle = median(list(map(Q,row)))
    opposite = (len(pos)*2>n and full<0) or (len(neg)*2>n and full>0)
    if opposite:
        ensure(middle*full<0,"strict majority inconsistent with median")
    return tally,mean(pos),mean(neg),full,middle,opposite


def omissions(row):
    ensure(len(row)>1,"need at least two splits")
    total = sum(row)
    values = [Q(total-v,len(row)-1) for v in row]
    ensure(mean(values)==mean(row),"unbalanced omission")
    return min(values),max(values),[j for j,x in enumerate(values) if x*total<0],[
        j for j,x in enumerate(values) if not x]


def reconstruct(records,archive,timer):
    """One missed landing has weight 1/width pp within a split."""
    hits = {}
    parts = defaultdict(Counter)
    presence = {}
    for s in SH:
        with timer.batch():
            pools = archive.starts(s)
            starts = [tuple(x) for group in pools for x in group]
            ensure(len(set(starts))==355 and tuple(map(len,pools))==WIDTHS,"repeated launch")
            presence[s] = "".join(str(int(t in starts)) for t in FOCUS)
            for a,arm in records[s].items():
                missed = [[0]*5 for _ in range(16)]
                where = set()
                for loc,mask in arm["misses"]:
                    ensure(loc not in where and 0<=loc<7100 and 0<mask<65536,"miss location")
                    where.add(loc)
                    k = loc%355
                    b = MAPPING[k]
                    origin = starts[k]
                    g = FOCUS.index(origin) if origin in FOCUS else 3
                    for j in range(16):
                        if mask&(1<<j):
                            missed[j][b]+=1
                            parts[s,a,j][g]-=Q(1,WIDTHS[b])
                for j,vals in enumerate(arm["hits"]):
                    ensure([20*w-v for w,v in zip(WIDTHS,missed[j],strict=True)]==vals,"bucket mismatch")
                    hits[s,a,j] = sum(Q(v,w) for v,w in zip(vals,WIDTHS,strict=True))
                    ensure(hits[s,a,j]==100+sum(parts[s,a,j].values()),"weight mismatch")
    return hits,parts,presence


def entries(folder,hits,timer):
    """A second accounting based on actions in the changed-path file."""
    events = defaultdict(Counter)
    for i,r in enumerate(get_table(folder,"cases")):
        if i%128==0:
            timer.check()
        if r["split"] not in SH:
            continue
        w = WIDTHS[int(r["bucket"])-1]
        before,first,after = (int(r[k]=="soft") for k in ("original","once","changed"))
        c = events[r["split"],r["arm"],r["scope"],r["order"]]
        c["once"]+=Q(first-before,w)
        c["later"]+=Q(after-first,w)
        c[r["kind"]]+=Q(after-before,w)
    seen = set()
    for i,r in enumerate(get_table(folder,"splits")):
        if i%128==0:
            timer.check()
        if r["panel"]!="SH":
            continue
        s,a,b,u,o = (r[k] for k in ("split","A","B","scope","order"))
        key = s,a,b,u,o
        ensure(key not in seen and (a,b) in PAIRS,"duplicate split row")
        seen.add(key)
        j = J[u]+ORDERS.index(o) if o!="012" else 0
        x,y = hits[s,a,j],hits[s,b,j]
        den = int(r["denominator"])
        ensure([Q(int(r[k])*100,den) for k in ("A_units","B_units","delta_units")]==
               [x,y,x-y],"wrong export")
        for arm in (a,b):
            c = events[s,arm,u,o]
            ensure(hits[s,arm,j]-hits[s,arm,0]==c["once"]+c["later"]==c["empty"]+c["tie"],
                   "action effects do not balance")
    ensure(len(seen)==36*4*6*3,"incomplete SH table")
    print("All",len(seen),"SH split rows and both decompositions agree")
    return events


def breakdown(row,parts,presence,j):
    members = sorted(set(presence.values()))
    groups = {k:[v for s,v in zip(SH,row,strict=True) if presence[s]==k] for k in members}
    ensure(sum(map(sum,groups.values()))==sum(row),"conditional population")
    for k,items in groups.items():
        print("pattern",k,"n",len(items),"W/T/L",counts(items),"group mean",fmt(mean(items)))
    for label in (1,0,-1):
        selected = [s for s,v in zip(SH,row,strict=True) if (v>0)-(v<0)==label]
        components = [sum((parts[s,"joint",j][g]-parts[s,"live",j][g] for s in selected),Q())/36
                      for g in range(4)]
        check = sum((row[SH.index(s)] for s in selected),Q())/36
        ensure(sum(components)==check,"physical launch allocations")
        print("contribution",label,"n",len(selected),[fmt(x) for x in components],
              "total",fmt(check),"with each focus",
              [sum(presence[s][i]=="1" for s in selected) for i in range(3)])
    print("most negative",[(s,fmt(x)) for s,x in sorted(zip(SH,row),key=lambda t:t[1])[:4]])


def compare(folder,hits,parts,presence,events,timer,detail):
    effects = {(r["A"],r["B"],r["order"]):r for r in get_table(folder,"effects")
               if r["panel"]=="SH" and r["scope"]=="both"}
    ensure(len(effects)==24,"incomplete effect exports")
    opposite = []
    for a,b in PAIRS:
        with timer.batch():
            def scores(j):
                return [hits[s,a,j]-hits[s,b,j] for s in SH]
            ref = mean(scores(0))
            for k,o in enumerate(ORDERS):
                j = 10+k if k else 0
                row = scores(j)
                tally,avg_win,avg_loss,full,middle,reverse = balance(row)
                if reverse:
                    opposite.append((a,b,o))
                report = effects[a,b,o]
                ensure(tally==[int(report["split_"+m]) for m in ("wins","ties","losses")] and
                       full==Q(100*int(report["delta_units"]),int(report["denominator"])),"released mean")
                lower,upper,turn,zero = omissions(row)
                first,later,missing,tie = [sum((events[s,a,"both",o][t]-events[s,b,"both",o][t]
                    for s in SH),Q())/36 for t in ("once","later","empty","tie")]
                empty_only = mean(scores(k))-ref
                tie_only = mean(scores(k+5 if k else 0))-ref
                cross = full-ref-empty_only-tie_only
                ensure(first+later==missing+tie==full-ref,"primary changes")
                for col,v in zip(("once","later","first_empty","first_tie","interaction"),
                                 (first,later,missing,tie,cross),strict=True):
                    ensure(abs(Q(report[col+"_pp"])-v)<=Q(1,10**12),"rounded decomposition")
                print(a,b,o,"W/T/L",tally,"mean on W and L",fmt(avg_win),fmt(avg_loss),
                      "full",fmt(full),"median",fmt(middle),"omit",fmt(lower),fmt(upper),
                      "flips",[SH[i] for i in turn],"ties",[SH[i] for i in zero])
                if detail or (a,b)==SH_MAP and o in ("102","120"):
                    print("E/T/interact",fmt(empty_only),fmt(tie_only),fmt(cross),
                          "by first type",fmt(missing),fmt(tie),"once and later",fmt(first),fmt(later))
                if (a,b)==SH_MAP and o in ("102","120"):
                    breakdown(row,parts,presence,j)
    print("Mean opposes strict majority",opposite)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--minutes",type=float,default=10)
    p.add_argument("--preview",action="store_true")
    p.add_argument("--detail",action="store_true")
    p.add_argument("--pilot",action="store_true")
    args = p.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    folder = ROOT/(".work/round6/preview" if args.preview else "report")
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            records = {s:read_record("replay",s) for s in SH}
            archive = Archive(ROOT,"SH")
        hits,parts,presence = reconstruct(records,archive,timer)
        if not args.pilot:
            with timer.batch():
                events = entries(folder,hits,timer)
            compare(folder,hits,parts,presence,events,timer,args.detail)
    print("timing only" if args.pilot else "verified", "elapsed",round(monotonic()-START,3),
          "longest",round(timer.max_elapsed,3),"peak",working_set_peak())


if __name__=="__main__":
    main()
