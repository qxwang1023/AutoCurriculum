"""Train, independently inspect, lock and score the R panel in that order."""
from datetime import datetime
import gzip
from pathlib import Path

from ..codec import canonical, fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.measure import evaluate
from ..feedback.plan import subjects
from ..feedback.runner import donor_key, get_tape, perform, validate_stamp
from ..feedback.seal import proof_path, proof_input, read_proof, saved, scored_path
from ..multi.design import batch_key
from ..multi.runner import load_batch, receipt
from ..runtime import checkpoint
from .decode import recover
from .plan import manifest
from .registration import registered, load_pool
from .selection import decision

NUMBER="121"


def bindings():
    base=Path(__file__).resolve().parents[1]
    src=["practice/"+m for m in ("confirm","compact","selection","decode","independent","statistics")]
    src+=["feedback/"+m for m in ("inference","witness","runner","seal","restore",
                                  "rule_bridge","rule_economy")]
    src+=["multi/runner","runtime"]
    return {m:hash_file(base/(m+".py")) for m in src}


def preflight(folder,cfg,meta,timer,*,create=False):
    if folder.name!=NUMBER or cfg["stage"]!="R" or len(meta["jobs"])!=1440:
        raise ValueError("incomplete confirmation roster")
    plan,_,idx=registered(timer.root)
    if cfg["binding"]!=decision(NUMBER,timer):
        raise ValueError("selection not frozen")
    stages=("094","120")
    if create and not (folder/"preflight.json").exists():
        if any((folder/d).exists() for d in ("batches","receipts","checks","audit.json",
                                              "lock.json","sealed","scores.json")):
            raise ValueError("cannot replace missing preflight")
        # Recalculate both choices from development evidence only. The selection
        # store is write-once and must still match both existing documents.
        from .selection import choose
        for stage in stages:
            choose(stage,timer)
    inputs={stage:{name:hash_file(folder.parent/stage/(name+".json"))
                   for name in ("config","manifest","decision","results","choice")}
            for stage in stages}
    notice=dict(assignment=idx["identity"],source=bindings(),methods=cfg["order"],panels=inputs,
                roster=meta["identity"],tests=plan["primary"],analysis=plan["analysis"],
                match=plan["match"],choice=fingerprint(cfg["binding"]))
    return store(folder/"preflight.json",notice,timer,create=create and not (folder/"batches").exists())


def note(timer,phase,key,num,total):
    suffix=" --resume" if phase=="train" else ""
    checkpoint(timer.root,f"python run.py practice {phase} --run 121 --minutes 25"+suffix,
               NUMBER,phase+" "+key,num,total)


def train_all(timer,folder,cfg,meta,index,limit,resume):
    if not resume and (folder/"receipts").exists():
        raise ValueError("use --resume")
    closed=any((folder/p).exists() for p in ("checks","audit.json","lock.json","sealed","scores.json"))
    total=len(meta["jobs"])
    previous=None
    added=done=0
    for job in subjects(cfg):
        timer.between()
        key=batch_key(*job[:3])
        stamp=receipt(folder,meta,key)
        if stamp:
            if stamp["steps"]!=cfg["steps"] or stamp["extra_steps"]!=0 or stamp["donor"]!=donor_key(cfg,job):
                raise ValueError("invalid R receipt")
            done+=1
            continue
        if closed:
            raise ValueError("cannot train a missing audited student")
        if limit is not None and added>=limit:
            break
        if previous!=job[0]:
            previous=job[0]
            tasks=load_pool(timer.root,index,previous,"train")
        receipt_new=perform(folder,cfg,meta,job,tasks,None,timer)
        done+=1
        added+=1
        note(timer,"train",key,done,total)
        if done==1 or done%60==0:
            print(f"R {done}/{total} {key} {receipt_new['seconds']:.2f}s",flush=True)
    print("R training",done,total,added,"new",done-added,"reused")
    return done


def prove(timer,folder,cfg,meta,job,tasks):
    from .independent import inspect
    key=batch_key(*job[:3])
    info,stamp=load_batch(folder,meta,key)
    donor=donor_key(cfg,job)
    tape=get_tape(folder,meta,donor)
    validate_stamp(meta,key,stamp,cfg,donor,fingerprint(tape) if tape else None)
    params=proof_input(folder,meta,key,stamp)
    check=inspect(cfg,job,info,stamp,tasks,tape,timer.check)
    store(proof_path(folder,key),dict(input=params,proof=check,digest=fingerprint(check)),timer)
    return check


def audit(timer,folder,cfg,meta,index,limit):
    total=len(meta["jobs"])
    path=folder/"audit.json"
    previous=None
    files={}
    digest=read_json(path) if path.exists() else None
    if not digest and ((folder/"lock.json").exists() or (folder/"sealed").exists()):
        raise ValueError("missing locked audit")
    if not digest and any(not (folder/"receipts"/(k+".json")).is_file() for k in meta["jobs"]):
        raise ValueError("all R students must finish training first")
    added=draws=frames=steps=0
    for n,job in enumerate(subjects(cfg),1):
        timer.between()
        key=batch_key(*job[:3])
        target=proof_path(folder,key)
        if target.exists():
            check=read_proof(folder,meta,key,expected=digest["files"][key] if digest else None)
        else:
            if digest:
                raise ValueError("missing bound proof")
            if limit is not None and added>=limit:
                print("R audit paused after",len(files))
                return
            if previous!=job[0]:
                previous=job[0]
                tasks=load_pool(timer.root,index,previous,"train")
            check=prove(timer,folder,cfg,meta,job,tasks)
            added+=1
            note(timer,"audit",key,n,total)
        if check["steps"]!=40000 or check["frames"]!=21:
            raise ValueError("incomplete paid training")
        steps+=check["steps"]
        frames+=check["frames"]
        draws+=check["counts"]["draws"]
        files[key]=hash_file(target)
        if n==1 or n%80==0:
            print("R audit",n,"of",total,added,"new",flush=True)
    if set(files)!=set(meta["jobs"]):
        raise ValueError("incomplete audit index")
    record=dict(roster=meta["identity"],steps=steps,frames=frames,draws=draws,extra_steps=0,files=files)
    print("R audit index",store(path,record,timer,create=digest is None),steps,frames,draws)
    return record


def lock(timer,folder,cfg,meta,*,create=False):
    timer.between()
    path=folder/"lock.json"
    if not path.exists():
        if not create or (folder/"sealed").exists() or (folder/"scores.json").exists():
            raise ValueError("R scoring requires the original complete training lock")
    preflight(folder,cfg,meta,timer)
    check=read_json(folder/"audit.json")
    if (check["roster"]!=meta["identity"] or set(check["files"])!=set(meta["jobs"])
            or check["steps"]!=40000*len(meta["jobs"]) or check["extra_steps"]!=0
            or check["frames"]!=21*len(meta["jobs"])):
        raise ValueError("partial training audit")
    draws=0
    for key in meta["jobs"]:
        timer.between()
        verified=read_proof(folder,meta,key,expected=check["files"][key])
        if verified["steps"]!=40000 or verified["frames"]!=21:
            raise ValueError("incomplete student")
        draws+=verified["counts"]["draws"]
    if draws!=check["draws"]:
        raise ValueError("unbound draw counts")
    link={key:hash_file(folder/(key+".json")) for key in ("manifest","decision","config","preflight","audit")}
    if not path.is_file():
        timer.between()
        today=datetime.now().astimezone().isoformat(timespec="seconds")
        store(path,dict(input=link,digest=fingerprint(link),created=today),timer)
    locked=read_json(path)
    if (locked["input"]!=link or locked["digest"]!=fingerprint(link) or
            datetime.fromisoformat(locked["created"]).utcoffset() is None):
        raise ValueError("invalid R lock")
    return hash_file(path)


def score(timer,folder,cfg,meta,index,limit):
    seal=lock(timer,folder,cfg,meta)
    marker=folder/"scores.json"
    committed=read_json(marker) if marker.is_file() else None
    if committed is not None and (committed["lock"]!=seal or set(committed["files"])!=set(meta["jobs"])):
        raise ValueError("incomplete bound scores")
    files={}
    previous=None
    total=len(meta["jobs"])
    added=0
    for n,job in enumerate(subjects(cfg),1):
        timer.between()
        key=batch_key(*job[:3])
        path=scored_path(folder,key)
        if path.is_file():
            saved(folder,key,seal,expected=committed["files"][key] if committed else None)
        elif committed is not None:
            raise ValueError("missing sealed student")
        elif limit is not None and added>=limit:
            print(len(files),"complete R outcomes. Repeat score to resume.")
            return
        else:
            if previous!=job[0]:
                previous=job[0]
                tasks=load_pool(timer.root,index,previous,"train")
                held=load_pool(timer.root,index,previous,"sealed")
                shift=load_pool(timer.root,index,previous,"shift")
            info,stamp=load_batch(folder,meta,key)
            raw=recover(cfg,tasks,info,stamp,timer.check)
            result=evaluate(cfg,raw,held,timer.check,shift=shift,keep=True)
            obj=dict(key=key,lock=seal,result=result,digest=fingerprint(result))
            store(path,gzip.compress(canonical(obj),compresslevel=5,mtime=0),timer)
            added+=1
            note(timer,"score",key,n,total)
        files[key]=hash_file(path)
        if n==1 or n%80==0:
            print("R score",n,"of",total,added,"new",flush=True)
    if set(files)!=set(meta["jobs"]):
        raise ValueError("partial score index")
    body=dict(lock=seal,files=files)
    print("R scores",store(marker,body,timer,create=committed is None),len(files))
    return body


def run(phase,timer,limit=None,resume=False):
    folder,cfg,meta,idx=manifest(NUMBER,timer)
    preflight(folder,cfg,meta,timer)
    if phase=="train":
        return train_all(timer,folder,cfg,meta,idx,limit,resume)
    if phase=="audit":
        return audit(timer,folder,cfg,meta,idx,limit)
    if phase=="lock":
        print("R lock",lock(timer,folder,cfg,meta,create=True))
        return
    if phase=="score":
        return score(timer,folder,cfg,meta,idx,limit)
    raise ValueError("unknown R phase")
