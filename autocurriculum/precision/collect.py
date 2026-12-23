"""Collect complete saved Z scores, including every paired start and tie."""
from collections import Counter
from itertools import groupby

from ..codec import read_json,hash_file
from ..feedback.collect import packed,flatten,support
from ..feedback.sensitivity import schedule_sensitivity
from ..practice.sensitivity import local_exposure
from .registration import pools
from .run import groups,label,load,lock,paths,read_scores,score_file
from .statistics import measure,analyze,CONTROLS
from .subsets import census
from .support import combine,diagnostics

FOCUS=(15,-4,8)


def inspect_cases(states,scene,split,samples,summary):
    """Pick launch examples after the complete analysis. Retain all joint outcomes."""
    for i,state in enumerate(states):
        b,h,v,f=state
        focus=(h,v,f)==FOCUS
        if focus:
            summary["focus"]["partitions"].append(split)
        for slot,student in enumerate(scene["students"]):
            flags={m:r["flags"][-1][i] for m,r in student.items()}
            ref=dict(split=split,slot=slot,task=i)
            if focus:
                counts=summary["focus"]
                counts["attempts"]+=1
                for m,w in flags.items():
                    counts["landings"][m]+=int(w)
                if flags["live"]=="0":
                    samples.setdefault("focus",ref)
                samples.setdefault("present",ref)
            for comparator in CONTROLS:
                code=flags["live"]+flags[comparator]
                counts=summary["paired"][comparator]
                key={"10":"won","01":"lost","11":"both_landed","00":"both_missed"}[code]
                counts[key]+=1
                if code in ("01","10"):
                    samples.setdefault(comparator+"_"+key,ref)


def phase_area(table):
    output={}
    for first,last in (("live","yoked"),("live","clock"),("yoked","clock")):
        diff=[x-y for x,y in zip(table[first]["macro"],table[last]["macro"],strict=True)]
        pieces=[(x+y)/40 for x,y in zip(diff,diff[1:])]
        if abs(sum(pieces)-table[first]["auc"]["mean"]+table[last]["auc"]["mean"])>1e-12:
            raise ValueError("area does not add up")
        output[first+"-"+last]=dict(early=sum(pieces[:4]),late=sum(pieces[4:]),difference=diff)
    return output


def coverage(origins,cfg):
    votes={}
    for m in CONTROLS:
        changes=[record["live"][2]-record[m][2] for record in origins.values()]
        votes[m]=dict(positive=sum(x>0 for x in changes),ties=changes.count(0),
                      negative=sum(x<0 for x in changes))
    worst={}
    for m in cfg["order"]:
        key=min(origins,key=lambda k:(origins[k][m][2]-origins[k][m][0],k))
        attempts,_,landed=origins[key][m]
        worst[m]=dict(state=key[1:],bucket=key[0]+1,attempts=attempts,landings=landed)
    return dict(observed=len(origins),votes=votes,worst=worst)


def collect(timer):
    folder,cfg,data,meta,plan,proof,digest=lock(timer)
    index=read_json(folder/"scores.json")
    if (index["lock"]!=digest or set(index["files"])!=set(meta["jobs"])
            or len(index["files"])!=576):
        raise ValueError("Z requires a full score census")
    hashes=dict(lock=digest,scores=hash_file(folder/"scores.json"),roster=proof["manifest"],
                registration=meta["assignment"],protocol=data["protocol"])
    rows={m:[] for m in cfg["order"]}
    pairs,errors=[],[]
    regional,samples,streams={},{},{}
    records=dict(steps=proof["steps"],frames=proof["frames"],students=proof["students"],
                 extra=proof["extra_steps"],draws=proof["draws"],landings=0,
                 paired={k:dict(won=0,lost=0,both_landed=0,both_missed=0) for k in CONTROLS},
                 focus=dict(state=FOCUS,partitions=[],attempts=0,landings={m:0 for m in cfg["order"]}))
    reasons=Counter()
    for split,units in groupby(groups(cfg),key=lambda g:g[0]):
        timer.between()
        held=pools(timer.root,data,split,"sealed")
        sizes=list(map(len,held))
        starts=flatten(held)
        regional[split]={}
        seeds=cfg["splits"][split]
        scene=dict(starts=starts,students=[{} for _ in seeds])
        for group in units:
            timer.between()
            k=label(group)
            if hash_file(paths(folder,k)[1])!=proof["files"][k]:
                raise ValueError("Z receipt changed")
            students,stamp=load(folder,cfg,meta,group)
            outcomes=read_scores(score_file(folder,k),digest,k,index["files"][k])
            for raw,cost,outcome in zip(students,stamp["costs"],outcomes,strict=True):
                m,seed=raw["method"],raw["seed"]
                slot=seeds.index(seed)
                row=measure(split,raw,cost,outcome,cfg["target"])
                row.update(shared=group[1],partner=seeds[slot^1],censored=int(bool(raw["cut"])),
                           wins=raw["wins"],draws=list(map(sum,zip(*raw["draws"],strict=True))))
                rows[m].append(row)
                support(regional[split],m,outcome,held)
                if m=="yoked":
                    pairs.append(dict(split=split,seed=seed,**raw["peer"]))
                if m=="live":
                    reasons.update(raw["reasons"])
                flags=["".join(entry["bits"]) for entry in outcome["curve"]]
                locations={i for i,s in enumerate(flags[-1]) if s=="0"}
                if (len(flags)!=21 or any(len(x)!=355 or set(x)-set("01") for x in flags)
                        or len(locations)!=len(outcome["errors"])):
                    raise ValueError("missing Z flight")
                records["landings"]+=21*355
                events={}
                for event in outcome["errors"]:
                    b,i=event["b"],event["i"]
                    task=sum(sizes[:b])+i
                    locations.remove(task)
                    events[str(task)]=event
                    errors.append(dict(split=split,seed=seed,method=m,task=task,start=held[b][i],**event))
                scene["students"][slot][m]=dict(flags=flags,miss=events,auc=row["auc"],end=row["end"])
        if any(set(s)!=set(rows) for s in scene["students"]):
            raise ValueError("unpaired Z launches")
        timer.between()
        inspect_cases(starts,scene,split,samples,records)
        streams[split]=packed(scene)
        if len(streams)%9==0:
            print("Read",len(streams),"of 36 sealed Z partitions",flush=True)
    if (records["landings"]!=3456*355*21 or
            sum(r["draw_count"] for group in rows.values() for r in group)!=proof["draws"]
            or sum(reasons.values())!=sum(r["draw_count"] for r in rows["live"])
            or any(sum(counts.values())!=1152*355 for counts in records["paired"].values())):
        raise ValueError("incomplete Z comparison")
    origins=combine(regional)
    records.update(examples=samples,reasons=dict(reasons),errors=len(errors),origins=coverage(origins,cfg))
    timer.between()
    results=analyze(cfg,plan,rows,pairs,timer.between)
    view=dict(config=cfg,plan=plan,hashes=hashes,records=records,clock="clock",**results)
    view.update(local=local_exposure(rows,pairs,view),tail=schedule_sensitivity(rows,pairs,cfg),
                progress=phase_area(view["table"]))
    view["subsets"]=census(view,rows,timer.between)
    view["support"],omissions=diagnostics(view,regional,origins,errors,timer.between)
    return view,rows,pairs,errors,origins,streams,omissions
