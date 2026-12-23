"""A second reader for the Z assignment, policy changes and endpoint misses."""
from base64 import b64decode
from collections import Counter
from math import isqrt,lcm
from random import Random
from statistics import mean
import zlib

from autocurriculum.codec import fingerprint, hash_file, read_json
from feedback_exposure import close
from feedback_physics import require, all_starts, partition, recoverable, verdict

METHODS=("clock","live","yoked")
SIZES=(107,89,71,53,35)
BASE=lcm(*SIZES)
SCALE=[BASE//n for n in SIZES]
DEN=dict(auc=200*BASE,end=5*BASE,strict=5*BASE,tie=5*BASE,unvisited=5*BASE)
TESTS=[["live",control,metric] for control in ("yoked","clock") for metric in ("auc","end")]


def assignments(root,timer,data):
    folder=root/"runs/122"
    registry=read_json(folder/"manifest.json")
    spec=read_json(folder/"config.json")
    prior=read_json(root/"runs/121/config.json")
    for name in ("config","scores","lock"):
        require(hash_file(root/"runs/121"/(name+".json"))==spec[name+"_121"],"changed R reference")
    require(spec==data["plan"]==read_json(root/"configs/precision.json")
            and registry["config"]==hash_file(folder/"config.json")
            and registry["protocol"]==hash_file(root/"docs/precision-protocol.md")==data["hashes"]["protocol"]
            and registry["identity"]==fingerprint({k:v for k,v in registry.items() if k!="identity"}),
            "assignment digest")
    require(spec["analysis"]==dict(resamples=32000,bootstrap_seed=2312123,positive_splits=27,
                                   intervals=[[800,31200],[100,31900]]) and spec["primary"]==TESTS
            and spec["match"]==dict(max_mean_tv=.03,max_gap=.015,min_overlap=.97,max_task_tv=.03)
            and spec["groups"]==[8,16,32] and spec["per_partition"]==32 and spec["partitions"]==36,
            "primary tests")
    cfg=data["config"]
    require(tuple(cfg["order"])==METHODS and cfg["steps"]==40000 and cfg["stride"]==2000
            and cfg["assignment"]==registry["identity"]
            and cfg["arms"]==dict(clock=prior["arms"]["challenger"],live=prior["arms"]["live"],
                                  yoked=prior["arms"]["yoked"])
            and all(cfg[k]==prior[k] for k in ("student","profile","target","random_floor","binding")),
            "different student, lesson or exposure rule")
    old=set()
    for run in ("044","082"):
        old.update(i for block in read_json(root/"runs"/run/"manifest.json")["splits"].values()
                   for i in [block["seed"],*block["seeds"]])
    registered=Random(231212203).sample(range(2100000000,3000000000),1188)
    require(old.isdisjoint(registered),"reused assignment")
    pool=all_starts()
    require([len(x) for x in pool]==[536,445,356,267,178],"independent feasible starts")
    sealed={}
    ids={}
    for j in range(36):
        timer.between()
        name=f"Z{j+1:02d}"
        row=registry["splits"][name]
        ids[name]=registered[36+j*32:68+j*32]
        require(row["seed"]==registered[j] and row["seeds"]==ids[name],"generator")
        parts=partition(pool,registered[j])
        for k,v in parts.items():
            path=folder/name/(k+".json")
            require(hash_file(path)==row["files"][k] and read_json(path)==v,"partition "+name)
        sealed[name]=parts["sealed"]
    require(ids==cfg["splits"] and set(registry["splits"])==set(ids),"complete partitions")
    shift=all_starts(17,20)
    require(read_json(folder/"shift.json")==shift and hash_file(folder/"shift.json")==registry["shift"],
            "transfer assignment")
    return ids,sealed,list(map(len,shift))


def final_masks(encoded):
    """Walk the change events directly, retaining only the final action sets."""
    stream=iter(zlib.decompress(b64decode(encoded,validate=True)))
    previous=0
    lookup={}
    population=[0]*21
    for first in stream:
        step=first
        while first==255:
            first=next(stream)
            step+=first
        h,tail=divmod(previous+step,512)
        v,band=divmod(tail,8)
        require(step>0 and 1<=h<=40 and band<=5,"invalid row ID")
        previous+=step
        time=mask=0
        for code in stream:
            if not code:
                break
            gap,choice=divmod(code,8)
            require(0<gap<=20-time and choice!=mask and 1<=choice<2**min(3,band+1),
                    "invalid policy event")
            if not time:
                population[gap]+=1
            time+=gap
            mask=choice
        else:
            raise ValueError("unterminated action list")
        require(mask>0,"absent mask")
        lookup[h,v-32,band]=mask
    require(len(lookup)==sum(population)>0 and not population[0],"bad policy")
    return lookup,sum(n*(21-t) for t,n in enumerate(population))


def error_record(start,event,masks):
    """Check only commands saved in the archive, without simulating a policy."""
    path=event["path"]
    require(verdict(tuple(start),path)=="0","a recorded error succeeded")
    first=False
    h,v,f=start
    for j,ch in enumerate(path,1):
        a=int(ch)
        band=f if f<=3 else 4+int(f>=isqrt(4*h+2*v*v)-1)
        mask=masks.get((h,v,band),0)
        choices=[x for x in range(min(2,f)+1) if mask>>x&1]
        require(a==(choices or [0])[0],"recorded mistake disagrees with mask")
        if not first:
            feasible=[x for x in range(min(2,f)+1)
                      if recoverable(h+v+x-1,v+x-1,f-x,24-j)]
            if a not in feasible:
                first=True
                kind="unvisited" if not mask else "strict" if len(choices)==1 else "tie"
                require(feasible and event["possible"]==feasible and event["mask"]==mask
                        and event["state"]==[h,v,f] and event["action"]==a and event["first"]==j
                        and event["kind"]==kind,"wrong retrospective error")
        v=v+a-1
        h=h+v
        f=f-a
    require(first,"no irreversible action in a missed flight")


def check_event_csv(r,entry,start,task):
    require(int(r["task"])==task and int(r["bucket"])==entry["b"]+1 and int(r["index"])==entry["i"]
            and r["path"].replace(" ","")==entry["path"] and int(r["step"])==entry["first"]
            and int(r["action"])==entry["action"] and r["kind"]==entry["kind"]
            and [int(r[k]) for k in ("height","velocity","fuel")]==start
            and [int(r["at_"+k]) for k in ("height","velocity","fuel")]==entry["state"]
            and list(map(int,r["viable"].split()))==entry["possible"]
            and sum(1<<int(v) for v in r["maximizers"].split())==entry["mask"],"miss CSV")


def score_record(group,outcome,student,scene,shift,student_csv,miss_csv,origins,job):
    masks,nrows=final_masks(student["policy"])
    frames=outcome["curve"]
    require(len(frames)==len(scene["flags"])==21 and list(map(len,outcome["shift"]))==shift,
            "curve or transfer dimensions")
    weights=[]
    best=[0]*5
    streak=0
    reached=None
    curves=[]
    for j,frame in enumerate(frames):
        bits=frame["bits"]
        require(frame["step"]==j*2000 and tuple(map(len,bits))==SIZES
                and "".join(bits)==scene["flags"][j] and set(scene["flags"][j])<={"0","1"},
                "embedded outcome flags")
        counts=[flag.count("1") for flag in bits]
        best=list(map(max,best,counts))
        success=sum(a*b for a,b in zip(counts,SCALE))
        weights.append(success)
        curves.append([x/n for x,n in zip(counts,SIZES)])
        streak=streak+1 if success>=4*BASE else 0
        if streak==3 and reached is None:
            reached=j*2000
    misses=set()
    for b,states in enumerate(group):
        all_bits=[frame["bits"][b] for frame in frames]
        for i,(s,history) in enumerate(zip(states,zip(*all_bits),strict=True)):
            if history[-1]=="0":
                misses.add((b,i))
            acc=origins[(b+1,*s)]
            acc[0]+=1
            acc[1]+=2*history.count("1")-int(history[0])-int(history[-1])
            acc[2]+=int(history[-1])
    value=Counter(auc=weights[0]+weights[-1]+2*sum(weights[1:-1]),end=weights[-1])
    require(len(misses)==len(outcome["errors"])==len(scene["miss"]),"endpoint misses")
    kinds=Counter()
    for e in outcome["errors"]:
        b,i=e["b"],e["i"]
        misses.remove((b,i))
        start=group[b][i]
        offset=sum(SIZES[:b])+i
        require(e==scene["miss"][str(offset)],"displayed diagnosis")
        error_record(start,e,masks)
        check_event_csv(miss_csv.pop((*job,str(offset))),e,start,offset)
        value[e["kind"]]+=SCALE[b]
        kinds[e["kind"]]+=1
    require(not misses and sum(value[k] for k in ("strict","tie","unvisited"))+value["end"]==DEN["end"],
            "unexplained Z miss")
    for key in DEN:
        close(value[key]/DEN[key],student_csv[key],key)
        if key in ("end","auc"):
            close(value[key]/DEN[key],scene[key],"embedded student")
        else:
            require(kinds[key]==int(student_csv["n_"+key]),"event count")
    for i,rate in enumerate(curves[-1],1):
        close(rate,student_csv["end_B"+str(i)],"bucket success")
    extra=dict(b5=curves[-1][-1],worst=min(curves[-1]),restricted_steps=reached or 40000,
               forget=sum((p-n)*k for p,n,k in zip(best,counts,SCALE))/(5*BASE),
               shift=mean(bits.count("1")/n for bits,n in zip(outcome["shift"],shift)))
    require(student_csv["reached"]==("" if reached is None else str(reached)),"arrival time")
    for k,v in extra.items():
        close(v,student_csv[k],k)
    return value,extra,curves,nrows
