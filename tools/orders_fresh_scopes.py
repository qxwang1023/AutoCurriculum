"""Attribute fresh versus whole-priority landing gaps using the original three scopes."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic

START=monotonic()
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels,ready,replayed,uniform_series
from autocurriculum.runtime import exclusive,working_set_peak
from tools.orders_reference import Archive,actions,ensure,play
from tools.orders_spread import SH,SC,L,WEIGHTS,WIDTHS,RATE,arm_scores,read_flexible

SCOPES=("empty","tie","both")
ORDERS=("012","021","102","120","201","210")
TABLES={s:[actions(s,o) for o in ORDERS] for s in SCOPES}
JOINT={"empty":(0,1,2,3,4,5),"tie":(0,6,7,8,9,10),"both":(0,11,12,13,14,15)}
NO_CHECK=lambda:None


def backwards(start,mask,scope,guard=NO_CHECK):
    """Condition once on each possible first departure from the deterministic prefix."""
    ensure(scope in SCOPES,"intervention type")
    def moves(s):
        m=mask(*s)
        ensure(type(m) is int and 0<=m<2<<min(2,s[2]),"illegal final decision")
        options=tuple(i for i in range(1+min(2,s[2])) if not m or m & (1<<i))
        typ="tie" if m else "empty"
        return typ,(options if scope in (typ,"both") else options[:1])

    def child(s,a):
        h,v,f=s
        v += a-1
        return h+v,v,f-a

    @lru_cache(maxsize=None)
    def value(s,t):
        if s[0]<=0:
            hit=int(s[1]>=-1)
            return hit,Q(hit)
        if s[0]>40 or not t:
            return 0,Q()
        if value.cache_info().misses%128==0:
            guard()
        _,legal=moves(s)
        children=[value(child(s,a),t-1) for a in legal]
        return children[0][0],sum(q for _,q in children)/len(legal)

    try:
        base,fresh=value(start,24)
        out=Counter(base=base,fresh=fresh)
        prefix=Q(1)
        point=start
        for t in range(23,-1,-1):
            typ,legal=moves(point)
            prefix /= len(legal)
            for a in legal[1:]:
                deterministic,conditional=value(child(point,a),t)
                out[typ]+=prefix*(conditional-base)
                out["once"]+=prefix*(deterministic-base)
                later=prefix*(conditional-deterministic)
                if later:
                    out["later_gain" if later>0 else "later_loss"]+=later
                out["mass_"+typ]+=prefix
            point=child(point,legal[0])
            if point[0]<=0 or point[0]>40:
                break
        out["same"]=prefix
        ensure(out["empty"]+out["tie"]==fresh-base==out["once"]+out["later_gain"]+out["later_loss"],
               "first and later attribution")
        ensure(prefix+out["mass_empty"]+out["mass_tie"]==1,"unsplit mass")
        return out
    finally:
        value.cache_clear()


def forward(start,lookup,scope,stop_after,guard=NO_CHECK):
    """Integer mass by depth and first departure type. Hold terminal states separate."""
    states={(start,0):RATE}
    total=[0,0,0]
    soft=[0,0,0]
    seen=0
    for tick in range(1,25):
        layer=Counter()
        for ((y,w,f),flag),mass in states.items():
            seen+=1
            if seen%256==0:
                guard()
            m=lookup(y,w,f)
            legal=(2<<min(f,2))-1
            ensure(type(m) is int and 0<=m<=legal,"illegal bit")
            options=m or legal
            low=options & -options
            if ((stop_after and flag) or (scope=="empty" and m) or (scope=="tie" and not m)):
                options=low
            share,rem=divmod(mass,options.bit_count())
            ensure(not rem and share>0,"integer probability")
            for a in range(3):
                if not (1<<a)&options:
                    continue
                passed=flag or (0 if 1<<a==low else 2 if m else 1)
                speed=w-1+a
                h=y+speed
                if h<1 or h>40 or tick==24:
                    total[passed]+=share
                    soft[passed]+=share*int(h<1 and speed>=-1)
                else:
                    layer[(h,speed,f-a),passed]+=share
        states=layer
        if not states:
            break
    ensure(sum(total)==RATE and not states and total[0]>0 and soft[0] in (0,total[0]),"tagged mass")
    return total,soft


def audit(start,lookup,scope,guard=NO_CHECK):
    result=backwards(start,lookup,scope,guard)
    total,soft=forward(start,lookup,scope,False,guard)
    check,first=forward(start,lookup,scope,True,guard)
    ensure(check==total and first[0]==soft[0]==result["base"]*total[0],"common prefix flags")
    ensure(result["fresh"]*RATE==sum(soft),"all probabilities")
    ensure((result["base"]+result["once"])*RATE==sum(first),"isolated first action")
    ensure(total[0]==RATE*result["same"],"common path probability")
    for idx,typ in enumerate(SCOPES[:2],1):
        ensure(result["mass_"+typ]*RATE==total[idx],"first divergence mass")
        ensure(result[typ]*RATE==soft[idx]-result["base"]*total[idx],"first divergence effect")
    return result


def effects(d):
    """Contrasts against the initial policy. Keep signed interactions, including zero."""
    out=[d[k]-d["base"] for k in SCOPES]
    return (*out,out[2]-out[0]-out[1])


def prefix(mask,row,frame):
    if mask not in row:
        return 0
    history=row[mask]
    ensure(len(history)==21 and history[frame]>0,"unknown stored final row")
    return history[frame]


def one(ref,rows,key,item,bits,guard):
    point,vector,expected=item
    lookup=lambda h,v,f:prefix(key(h,v,f),rows,20)
    data={}
    full={}
    for s in SCOPES:
        guard()
        raw=audit(point,lookup,s,guard)
        six=tuple(int(play(point,rows,key,20,a)[3]=="soft") for a in TABLES[s])
        ensure(six==tuple(1-((bits>>i)&1) for i in JOINT[s]),"fixed priority outcome")
        ensure(raw["base"]==six[0],"original flag")
        if s=="both":
            ensure(vector==six and raw["fresh"]==expected and raw["same"]<1,"full lottery parity")
        raw["whole"]=Q(sum(six),6)
        data[s]=raw
        full[s]=six
    receipt=canonical([*ref,*(f'{int(data[k]["fresh"]*RATE):016x}' for k in SCOPES)]).decode("ascii")
    return data,full,receipt


def frequency(freq,tag,x):
    freq[tag+("_pos" if x>0 else "_neg" if x<0 else "_zero")]+=1


def scope_census(freq,d):
    freq["flexible"]+=1
    gaps={"base":Q()}
    for k,t in d.items():
        gaps[k]=t["fresh"]-t["whole"]
        frequency(freq,k,gaps[k])
        if t["later_gain"]:
            freq[k+"_later_gain"]+=1
        if t["later_loss"]:
            freq[k+"_later_loss"]+=1
        if t["later_gain"] and t["later_loss"]:
            freq[k+"_both_directions"]+=1
    interaction=effects(gaps)[3]
    frequency(freq,"difference_interaction",interaction)
    if not gaps["both"] and (gaps["tie"] or gaps["empty"]):
        freq["hidden_single"]+=1
    for field in ("fresh","whole"):
        levels={k:t[field] for k,t in d.items()}
        levels["base"]=d["both"]["base"]
        frequency(freq,"interaction_"+field,effects(levels)[3])


def partition(timer,src,book,name,raw,uniform,index,pilot,ledger,counts):
    started=monotonic()
    stress=name.startswith("SC")
    arms=("joint","live") if stress else ("live","peer","clock","prior","joint")
    with timer.batch():
        people=src.splits[name]
        starts=src.starts(name)
        rows={a:index.pop((name,a),{}) for a in arms}
        base={a:arm_scores(name,people,starts,raw[a],uniform[a],rows[a]) for a in arms}
        failures={a:dict(raw[a]["misses"]) for a in arms}
        # Include all flights in the baseline. Every correction is zero off the flexible index.
        result=defaultdict(Counter)
        whole=defaultdict(list)
        jobs=defaultdict(dict)
        for a in arms:
            if not stress:
                score=base[a][0].whole[0]
                result[a,0]["base"]=score
                for k in SCOPES:
                    whole[a,k]=[score]*6
                    result[a,0]["fresh."+k]=score
            for item,info in rows[a].items():
                seed,b,pos=item
                member=people.index(seed)
                jobs[member//2].setdefault((a,seed),[]).append((b,pos,info))
            if pilot:
                # Timing only: also exercise all starts for the designated first dyad.
                for seed in people[:2]:
                    if stress:
                        orig=[(4,starts[4].index(x),x) for x in ((14,-4,8),(15,-4,8))]
                    else:
                        orig=[(b,i,s) for b,g in enumerate(starts) for i,s in enumerate(g)]
                    jobs[0][a,seed]=[(b,i,rows[a].get((seed,b,i),(s,None,None))) for b,i,s in orig]
    touched=0
    pressure={}
    for g in ([0] if pilot else sorted(jobs)):
        with timer.batch():
            for arm,seed,table,_ in book.pair(name,g):
                if (arm,seed) not in jobs[g]:
                    continue
                key=book.keys[arm]
                m=people.index(seed)
                for b,pos,entry in jobs[g].pop((arm,seed)):
                    coord=entry[0]
                    if pilot and entry[1] is None:
                        reader=lambda h,v,f:prefix(key(h,v,f),table,20)
                        for scope in SCOPES:
                            out=audit(coord,reader,scope,timer.check)
                            ensure(out["same"]==1,"missing flexible position")
                        touched+=1
                        if not touched%32:
                            timer.check()
                        continue
                    offset=2*m+coord[0]-14 if stress else 355*m+sum(WIDTHS[:b])+pos
                    bits=failures[arm].get(offset,0)
                    d,flags,proof=one((name,arm,seed,b,pos),table,key,entry,bits,timer.check)
                    touched+=1
                    if pilot:
                        continue
                    ledger.append(proof)
                    scope_census(counts[name[:2],arm],d)
                    if stress:
                        pressure[arm,offset]=d,flags
                        continue
                    w=WEIGHTS[b]
                    out=result[arm,0]
                    for k,t in d.items():
                        out["fresh."+k]+=w*(t["fresh"]-t["base"])
                        for label in ("empty","tie","once","later_gain","later_loss"):
                            out[k+"."+label]+=w*t[label]
                        for j,bit in enumerate(flags[k]):
                            whole[arm,k][j]+=w*(bit-t["base"])
            ensure(not jobs[g],"unread student")
    if pilot:
        print("timing only",name,"locations",touched,"s",round(monotonic()-started,3),flush=True)
        return
    with timer.batch():
        ensure(touched==sum(map(len,rows.values())),"full index")
        for a in arms:
            if stress:
                # Use the same priority on both starts for whole order and
                # independent per-step streams on the two starts for fresh.
                for i in range(4):
                    result[a,i]["base"]=base[a][i].whole[0]
                    for k in SCOPES:
                        whole[a,k,i]=[0]*6
                for member,firm in enumerate(raw[a]["firm"]):
                    for k in SCOPES:
                        two=[]
                        for offset in (2*member,2*member+1):
                            if (a,offset) in pressure:
                                values,flags=pressure[a,offset]
                                two.append((values[k]["fresh"],flags[k]))
                            else:
                                bit=int(offset not in failures[a])
                                two.append((Q(bit),(bit,)*6))
                        (x,xs),(y,ys)=two
                        for i,p in enumerate((x,y,x*y,x*y*firm)):
                            result[a,i]["fresh."+k]+=p
                        for z,(u,v) in enumerate(zip(xs,ys,strict=True)):
                            for i,bit in enumerate((u,v,u*v,u*v*firm)):
                                whole[a,k,i][z]+=bit
            for i,core in enumerate(base[a]):
                r=result[a,i]
                ensure(r["fresh.both"]==core.mean,"overall expected outcomes")
                for k in SCOPES:
                    six=whole[a,k,i] if stress else whole[a,k]
                    expected=[raw[a]["hits"][q][i] if stress else
                              sum(x*w for x,w in zip(raw[a]["hits"][q],WEIGHTS,strict=True))
                              for q in JOINT[k]]
                    ensure(six==expected,"fixed totals")
                    r["whole."+k]=Q(sum(six),6)
                    if not stress:
                        ensure(r[k+".empty"]+r[k+".tie"]==r["fresh."+k]-r["base"]==
                               r[k+".once"]+r[k+".later_gain"]+r[k+".later_loss"],"SH identities")
    print("checked",name,touched,"s",round(monotonic()-started,3),flush=True)
    return result


def summarize(label,records,den,stress):
    def group(key):
        data=Counter()
        for block in records:
            data.update(block[key])
        return data
    a,b,i=("joint","live",SC.index(label)) if stress else (*label.split("-"),0)
    first,second=group((a,i)),group((b,i))
    gap=first.copy()
    gap.subtract(second)
    def fmt(q):
        return f"{float(100*Q(q,den)):+.9f}"
    def show(values):
        return [fmt(x) for x in values]
    print(label,"012",fmt(gap["base"]))
    rem={}
    for name in ("fresh","whole"):
        scores={k:gap[name+"."+k] for k in SCOPES}
        scores["base"]=gap["base"]
        rem[name]=effects(scores)
        print(label,name,"levels",*show(scores[k] for k in SCOPES),
              "changes and interaction",*show(rem[name]))
    print(label,"lottery difference and interaction",*show(x-y for x,y in zip(rem["fresh"],rem["whole"])))
    if not stress:
        for k in SCOPES:
            change=gap["fresh."+k]-gap["base"]
            later=gap[k+".later_gain"]+gap[k+".later_loss"]
            ensure(change==gap[k+".once"]+later==gap[k+".empty"]+gap[k+".tie"],"signed sum")
            print(label,k,"by first empty tie once later",
                  *show([gap[k+".empty"],gap[k+".tie"],gap[k+".once"],later]),
                  "gross later A+ A- B+ B-",*show(z[k+"."+t] for z in (first,second)
                                               for t in ("later_gain","later_loss")))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preview",action="store_true")
    p.add_argument("--pilot",action="store_true")
    p.add_argument("--minutes",type=float,default=45)
    args=p.parse_args()
    timer=ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        src=panels(timer)
        with timer.batch():
            original=replayed(timer,src)
            uniform=uniform_series(timer,src)
            ready(original)
            ready(uniform)
        index=read_flexible(timer,ROOT/(".work/round6/preview" if args.preview else "report"))
        ledger=[]
        counts=defaultdict(Counter)
        for panel in ("SC","SH"):
            with timer.batch():
                archive=Archive(ROOT,panel)
            records=[]
            for name in src[panel].splits:
                if args.pilot and not name.endswith("01"):
                    continue
                with timer.batch():
                    raw=original.read(name)
                    values=uniform.read(name)["arms"]
                records.append(partition(timer,src[panel],archive,name,raw,values,index,
                                         args.pilot,ledger,counts))
            if not args.pilot:
                with timer.batch():
                    for k in (SC if panel=="SC" else SH):
                        summarize(k,records,96 if panel=="SC" else 3600*L,panel=="SC")
        if not args.pilot:
            with timer.batch():
                ensure(not index and len(ledger)==2995,"flexible positions")
                for k,v in sorted(counts.items()):
                    print(*k,dict(v))
                print("Scoped probability digest",len(ledger),
                      sha256("\n".join(sorted(ledger)).encode("ascii")).hexdigest())
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
