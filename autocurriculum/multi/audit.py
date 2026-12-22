"""Replay the training ledger against the student and its teacher before sealing."""
from pathlib import Path

from ..audit import audit_flight
from ..codec import ROOT, canonical, fingerprint, hash_file, read_json, write_json
from ..runtime import Budget, checkpoint, exclusive
from ..student import Student
from ..teachers import choose
from ..training import epsilon, stream
from ..world import HORIZON, step
from .design import BASE, batch_key, file_hash, jobs, load_pool, load_run, study
from .engine import teacher_for
from .runner import load_batch, paths, receipt


def inspect(info,cfg,job,pool,guard):
    split,seed,m=job
    raw=info["raw"]
    if (raw["seed"]!=seed or raw["method"]!=m or raw["steps"]!=cfg["steps"]
        or raw.get("encoding","width3")!=("width3" if m=="original" else "partial")
        or info["full"]!=cfg["full"]):
        raise ValueError("student identity mismatch")
    clock=list(range(0,cfg["steps"]+1,cfg["stride"]))
    for frames in (raw["snapshots"],info["dev"]):
        if [row["step"] for row in frames]!=clock or any(r["label"]!="regular" for r in frames):
            raise ValueError("misaligned checkpoints")
    if len(info["q_hashes"])!=len(clock) or len(raw["decisions"])!=len(clock):
        raise ValueError("missing policy certificates")
    settings=cfg["student"]
    model=Student(settings["alpha"],settings["gamma"],raw.get("encoding","width3"))
    sizes=list(map(len,pool))
    teacher=teacher_for(m,cfg["methods"][m],sizes,cfg["teacher"])
    srng,trng,rrng=stream(seed,"student"),stream(seed,"teacher"),stream(seed,"revisit")
    tasks=[stream(seed,"start-"+str(i)) for i in range(5)]
    ticks=0
    censored=0
    def verify_frame(pick):
        j=ticks//cfg["stride"]
        if (info["q_hashes"][j]!=fingerprint(model.snapshot()) or
            canonical(raw["decisions"][j])!=canonical(pick)):
            raise ValueError("checkpoint or decision diverged")
    verify_frame(None)
    for row,(b,ix,seq,outcome) in enumerate(raw["records"]):
        if row%128==0:
            guard()
        probs,rule,reason=teacher.plan(ticks,cfg["steps"])
        if abs(sum(probs)-1)>1e-12 or min(probs)<0 or choose(probs,trng)!=b:
            raise ValueError("incorrect bucket draw")
        revisit=teacher.revisit(b,rrng) if m not in BASE else None
        expected=tasks[b].randrange(sizes[b]) if revisit is None else revisit
        if expected!=ix:
            raise ValueError("incorrect within-bucket task")
        choice=[ticks,b,ix,rule+("_revisit" if revisit is not None else ""),probs[b],reason]
        state=origin=pool[b][ix]
        audit_flight(origin,seq,outcome)
        for i,ch in enumerate(seq):
            action=int(ch)
            if action!=model.act(state,epsilon(ticks,cfg["steps"],settings),srng):
                raise ValueError("student random stream diverged")
            nxt,reward,done=step(state,action,HORIZON-i)
            model.update(state,action,reward,nxt,bool(done))
            ticks+=1
            state=nxt
            if ticks%cfg["stride"]==0:
                verify_frame(choice)
        if not outcome:
            if ticks!=cfg["steps"]:
                raise ValueError("unexpected censoring")
            censored+=1
        elif m in BASE:
            teacher.record(b,outcome=="soft")
        else:
            teacher.record_lesson(b,ix,origin,seq,outcome=="soft")
    if ticks!=cfg["steps"]:
        raise ValueError("unequal interaction budget")
    return dict(steps=ticks,lessons=len(raw["records"]),censored=censored,frames=len(clock))


def proof_file(folder,key):
    return folder/"checks"/(key+".json")


def proof_signature(folder,meta,key,stamp):
    return dict(identity=meta["identity"],key=key,raw=stamp["hash"],
                receipt=hash_file(paths(folder,key)[1]),auditor=file_hash(Path(__file__)))


def audit(number,minutes=20,*,root=ROOT,start=None,max_batches=None,verbose=True):
    timer=Budget(minutes,root,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(root):
        folder,cfg,meta=load_run(number,root)
        _,assignment=study(root)
        if assignment["identity"]!=meta["assignment"]:
            raise ValueError("assignment changed")
        n=len(meta["jobs"])
        new=0
        previous=None
        checks={}
        total_steps=lessons=frames=0
        command=f"python run.py multi audit --run {number} --minutes 20"
        for i,job in enumerate(jobs(cfg),1):
            timer.between()
            key=batch_key(*job)
            stamp=receipt(folder,meta,key)
            if not stamp or stamp["extra_steps"] or stamp["steps"]!=cfg["steps"]:
                raise ValueError("missing receipt or unequal budget "+key)
            cert=proof_file(folder,key)
            identity=proof_signature(folder,meta,key,stamp)
            if cert.exists():
                body=read_json(cert)
                if body["input"]!=identity or body["digest"]!=fingerprint(body["proof"]):
                    raise ValueError("audit mismatch "+key)
            else:
                if (folder/"lock.json").exists():
                    raise ValueError("locked proof is missing")
                if max_batches is not None and new>=max_batches:
                    return None
                if previous!=job[0]:
                    previous=job[0]
                    pool=load_pool(root,assignment,previous,"train")
                info,_=load_batch(folder,meta,key,restore=True)
                if stamp["decisions"]!=fingerprint(info["raw"]["decisions"]):
                    raise ValueError("decision digest changed")
                for row in info["dev"]:
                    if ([len(x) for x in row["bits"]]!=assignment["counts"]["dev"] or
                        set("".join(row["bits"]))-set("01")):
                        raise ValueError("invalid development evidence")
                result=inspect(info,cfg,job,pool,timer.check)
                body=dict(input=identity,proof=result,digest=fingerprint(result))
                timer.reserve(1024)
                timer.check()
                write_json(cert,body)
                new+=1
                checkpoint(root,command,number,"audit "+key,i,n)
            checks[key]=hash_file(cert)
            total_steps+=body["proof"]["steps"]
            lessons+=body["proof"]["lessons"]
            frames+=body["proof"]["frames"]
            if verbose and i%56==0:
                print(f"Audited {i}/{n}, {key}",flush=True)
        if total_steps!=n*cfg["steps"]:
            raise ValueError("unequal verified budget")
        data=dict(identity=meta["identity"],files=checks,total_steps=total_steps,
                  lessons=lessons,frames=frames,extra_steps=0)
        index=folder/"audit.json"
        if index.exists():
            if read_json(index)!=data:
                raise ValueError("different audit index")
        else:
            timer.check()
            write_json(index,data)
        if verbose:
            print(f"Audited {n} jobs, {total_steps:,} steps, {lessons:,} lessons, {frames:,} checkpoints, {new} new")
        return data
