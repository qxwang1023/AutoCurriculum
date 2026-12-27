"""Distinguish failures of physical reachability from absence of an eligible recovery."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from time import monotonic
import sys

START=monotonic()
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels,ready,replayed,extension_series
from autocurriculum.orders.fresh import series_for
from autocurriculum.runtime import checkpoint,exclusive,working_set_peak
from tools.orders_fresh_verify import unpack_independent
from tools.orders_reference import actions,Archive,ensure,loss,play,possible
from tools.orders_spread import JOINT,WIDTHS

ORDERS=("012","021","102","120","201","210")
PREF=tuple(actions("both",o) for o in ORDERS)
FOCUS=((14,-4,8),(15,-4,8))
NO_CHECK=lambda:None


def menu(f,m):
    ensure(type(f) is type(m) is int and f>=0 and 0<=m<2<<min(2,f),"stored mask or reserve")
    return tuple(a for a in range(min(f,2)+1) if not m or (m>>a)&1)


def shortest(point,read,goal=True,guard=NO_CHECK):
    """Explore only the actual maximizing sets. Merge equal states at matching times."""
    pending={point:()}
    best=None
    nodes=0
    for tick in range(1,25):
        future={}
        for state,path in pending.items():
            nodes+=1
            if nodes%128==0:
                guard()
            h,v,f=state
            choices=menu(f,read(*state))
            for a in choices:
                candidate=path if a==choices[0] else path+((tick,a),)
                if best is not None and (len(best),best)<=(len(candidate),candidate):
                    continue
                speed=v-1+a
                height=h+speed
                if height<=0 or height>40 or tick==24:
                    if (height<=0 and speed>=-1)==goal:
                        best=candidate
                else:
                    child=height,speed,f-a
                    prev=future.get(child)
                    if prev is None or (len(candidate),candidate)<(len(prev),prev):
                        future[child]=candidate
        pending=future
        if not pending:
            break
    return best


def confirm(start,read,overrides,goal):
    """Replay the witness directly. A dash is a missing observation, not a thrust."""
    h,v,f=start
    use=dict(overrides)
    tape=[]
    actual=[]
    ensure(len(use)==len(overrides),"repeated override")
    for t in range(1,25):
        m=read(h,v,f)
        options=menu(f,m)
        a=use.pop(t,options[0])
        ensure(a in options,"non-maximizing override")
        if a!=options[0]:
            actual.append((t,a))
            tape.append((t,(h,v,f),m,options[0],a))
        f-=a
        v+=a-1
        h+=v
        if h<1 or h>40 or t==24:
            ensure(not use and tuple(actual)==overrides,"nonminimal or late override")
            ensure((h<1 and v>=-1)==goal,"certificate outcome")
            return tape
    raise ValueError("missing terminal")


@lru_cache(maxsize=100000)
def duration(h,v,t):
    """Touch down at exactly t with speed -1, hence total thrust t-v-1."""
    if not 1<=h<=40 or not 1<=t<=24 or not 0<=t-v-1<=2*t:
        return False
    if t==1:
        return h==1 and -2<=v<=0
    return any(duration(h+w,w,t-1) for w in (v-1,v,v+1))


def can_land(h,v,f,t):
    ensure(f>=0 and 0<=t<=24,"physical domain")
    if h<=0:
        return v>=-1
    return any(duration(h,v,d) for d in range(1,min(t,f+v+1)+1))


def first_loss(point,old):
    """Retrospective physical checks only. No policy sees a feasibility result."""
    masks,moves,_,outcome=old
    where=loss(point,moves,outcome)
    ensure(where is not None and can_land(*point,24),"not an original reachable failure")
    h,v,f=point
    for tick,(m,chosen) in enumerate(zip(masks,moves,strict=True),1):
        state=(h,v,f)
        viable=[]
        eligible=menu(f,m)
        for a in range(min(f,2)+1):
            w=v+a-1
            child=h+w,w,f-a,24-tick
            direct=possible(*child)
            ensure(direct==can_land(*child),"duration and forward feasibility disagree")
            if direct:
                viable.append(a)
        ensure(viable and chosen==eligible[0],"physical prefix or original action")
        if chosen not in viable:
            ensure(tick==where,"irreversible step")
            kind="missing" if not m else "tied" if len(eligible)>1 else "unique"
            return tick,state,m,kind,eligible,tuple(viable),tuple(i for i in viable if i in eligible)
        f-=chosen
        v+=chosen-1
        h+=v
    raise ValueError("no loss of reachability")


def can_differ(start,old):
    f=start[2]
    for m,a in zip(old[0],old[1],strict=True):
        if (not m and f>0) or (m & (m-1)):
            return True
        f-=a
    return False


def person(timer,panel,group,arm,seed,rows,key,flag,points,counts,per_bucket,missing,examples,proof):
    member=group.index(seed)
    ensure(len(flag)==21*355 and not set(flag)-{"0","1"},"original stream")
    stress=panel.startswith("SC")
    for j in (range(6,21) if not stress and arm in ("live","peer") else (20,)):
        timer.check()
        def read(h,v,f):
            ix=key(h,v,f)
            if ix not in rows:
                return 0
            series=rows[ix]
            ensure(len(series)==21 and series[-1]>0,"invalid original row")
            return series[j]
        for idx,(b,i,coord,k) in enumerate(points):
            if not idx%128:
                timer.check()
            table=counts[arm,j,coord[0] if stress else 0]
            position=member*len(points)+idx
            bit=flag[j*355+k]=="1"
            old=play(coord,rows,key,j,PREF[0])
            ensure((old[3]=="soft")==bit,"original flag")
            variable=can_differ(coord,old)
            if not bit or variable:
                hits=tuple(int(play(coord,rows,key,j,rule)[3]=="soft") for rule in PREF)
            else:
                hits=(1,)*6
            if j==20:
                m=missing[arm].get(position,0)
                ensure(hits==tuple(1-((m>>c)&1) for c in JOINT),"endpoint mask")
            for x,hit in enumerate(hits):
                per_bucket[arm,j,b,x]+=hit
            table["positions"]+=1
            if bit:
                table["soft"]+=1
                if variable:
                    changed=shortest(coord,read,False,timer.check)
                    ensure(all(hits) or changed,"missing losing policy path")
                    if changed:
                        confirm(coord,read,changed,False)
                        table["vulnerable"]+=1
                continue
            table["fail"]+=1
            witness=shortest(coord,read,True,timer.check)
            ensure(not any(hits) or witness,"missing winning policy path")
            route=confirm(coord,read,witness,True) if witness is not None else []
            # Both policy paths and the support check are finished before consulting physics.
            step,state,mask,kind,offered,physical,allowed=first_loss(coord,old)
            possible_flag=bool(allowed)
            table[kind]+=1
            table[kind+"_safe"]+=int(possible_flag)
            table["safe"]+=int(possible_flag)
            table["at_one"]+=int(step==1)
            table["has_choice"]+=int(variable)
            table["choice_before_loss"]+=int(can_differ(coord,(old[0][:step-1],old[1][:step-1])))
            table["no_choice_to_loss"]+=int(not can_differ(coord,(old[0][:step],old[1][:step])))
            table["whole"]+=int(any(hits))
            table["recoverable"]+=int(witness is not None)
            table["only_fresh"]+=int(witness is not None and not any(hits))
            if witness is not None:
                ensure(1<=witness[0][0]<=step,"change comes too late")
                table["before_loss"]+=int(witness[0][0]<step)
            if j==20 and possible_flag and witness is None:
                table["safe_without_recovery"]+=1
            case=(panel,arm,seed,j,b+1,i,coord,hits,step,state,mask,offered,physical,route)
            proof["endpoint" if j==20 else "fresh"].append(canonical(case))
            if (not stress and witness is not None and
                    (arm,j) in {("live",7),("peer",6)}):
                examples[arm,j,"last"].append(case)
            if j==20 and possible_flag and witness is None:
                sample=examples[arm,j,"closed_"+panel[:2]]
                if not sample:
                    sample.append(case)


def process(timer,archive,name,original,curve,parity,pilot,examples,proof):
    begin=monotonic()
    stress=name.startswith("SC")
    with timer.batch():
        groups=archive.cfg["splits"][name]
        pools=archive.starts(name)
        ensure(tuple(map(len,pools))==WIDTHS,"starts")
        points=[(b,i,tuple(point),sum(WIDTHS[:b])+i)
                for b,pool in enumerate(pools) for i,point in enumerate(pool)
                if not stress or tuple(point) in FOCUS]
        if stress:
            points.sort(key=lambda x:x[2][0])
            ensure(tuple(p[2] for p in points)==FOCUS,"stress coverage")
        else:
            ensure(len(points)==355,"SH start size")
        counts=defaultdict(Counter)
        per_bucket=Counter()
        missing={a:dict(o["misses"]) for a,o in original.items()}
        arms={a:[] for a in original}
    for g in range(1 if pilot else len(groups)//2):
        with timer.batch():
            for arm,seed,rows,observed in archive.pair(name,g):
                if arm not in arms:
                    continue
                arms[arm].append(seed)
                person(timer,name,groups,arm,seed,rows,archive.keys[arm],observed[0],points,counts,
                       per_bucket,missing,examples,proof)
    if not pilot:
        with timer.batch():
            expected=None if stress else unpack_independent(parity)[1]
            for arm,seeds in arms.items():
                ensure(seeds==groups,"enrollment order")
            for (arm,j,h),v in counts.items():
                ensure(v["fail"]==v["unique"]+v["missing"]+v["tied"]==
                       v["positions"]-v["soft"],"loss partition")
                ensure(v["positions"]==(6 if stress else 7100),"incomplete positions")
                if stress:
                    ensure(v["soft"]==original[arm]["hits"][0][h-14],"stress original")
                else:
                    matrix=[[per_bucket[arm,j,b,x] for x in range(6)] for b in range(5)]
                    ensure(matrix==curve["curves"][arm][j],"six original bucket totals")
                    if arm in expected:
                        ensure((v["recoverable"],v["vulnerable"])==expected[arm][j][1:],
                               "eligibility and fresh mass disagree")
    print("timing" if pilot else "checked",name,sum(v["positions"] for v in counts.values()),
          "s",round(monotonic()-begin,3),flush=True)
    return counts


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--pilot",action="store_true")
    p.add_argument("--minutes",type=float,default=60)
    a=p.parse_args()
    timer=ReplayBudget(a.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        panels_in=panels(timer)
        with timer.batch():
            replay=replayed(timer,panels_in)
            curve=extension_series(timer,panels_in)
            fresh=series_for(timer,panels_in["SH"])
            for s in (replay,curve,fresh):
                ready(s)
        proof=defaultdict(list)
        examples=defaultdict(list)
        total=0
        for panel in ("SC","SH"):
            with timer.batch():
                book=Archive(ROOT,panel)
                overview=defaultdict(Counter)
            for name in panels_in[panel].splits:
                if a.pilot and not name.endswith("01"):
                    continue
                with timer.batch():
                    original=replay.read(name)
                    extra,estimate=(curve.read(name),fresh.read(name)) if panel=="SH" else (None,None)
                values=process(timer,book,name,original,extra,estimate,a.pilot,examples,proof)
                if a.pilot:
                    continue
                with timer.batch():
                    for key,v in values.items():
                        overview[key].update(v)
                        total+=v["positions"]
                    checkpoint(ROOT,"python tools/orders_rescues.py --minutes 60","1148",
                               "eligible continuations "+name,int(name[2:]),len(panels_in[panel].splits))
            if not a.pilot:
                for (arm,j,h),v in sorted(overview.items()):
                    print(panel,arm,j*2000,h,dict(v))
        if not a.pilot:
            ensure(total==8435184,"launch coverage")
            for key,items in sorted(examples.items()):
                for example in items:
                    print("example",key,example)
            with timer.batch():
                print("All",total,"positions, digest of failed 012 positions only")
                for phase in ("endpoint","fresh"):
                    print("Failures",phase,len(proof[phase]),sha256(b"\n".join(sorted(proof[phase]))).hexdigest())
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
