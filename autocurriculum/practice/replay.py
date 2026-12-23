"""Inspect one training draw or reproduce a student from a fixed list of starts."""
from ..codec import fingerprint, hash_file, read_json
from ..multi.design import batch_key
from ..multi.runner import load_batch
from ..training import learning_digest
from .registration import load_pool
from ..feedback.engine import train
from ..feedback.files import checked, store
from ..feedback.plan import subjects
from .plan import manifest
from .confirm import NUMBER, preflight
from ..feedback.seal import proof_path


def lookup(key,timer):
    folder,cfg,meta,data = manifest(NUMBER,timer)
    preflight(folder,cfg,meta,timer)
    choices = list(subjects(cfg))
    job = next((j for j in choices if batch_key(*j[:3]) == key),None) if key else next(
        j for j in choices if j[2]=="live")
    if job is None:
        raise ValueError("choose a registered split-seed-method job")
    name = batch_key(*job[:3])
    if not (folder/"lock.json").is_file():
        raise ValueError("training history must be locked first")
    lock = read_json(folder/"lock.json")
    if lock["digest"] != fingerprint(lock["input"]) or lock["input"]["manifest"] != hash_file(folder/"manifest.json"):
        raise ValueError("invalid training lock")
    audit = checked(folder/"audit.json",lock["input"]["audit"])
    proof = checked(proof_path(folder,name),audit["files"][name])
    info,stamp = load_batch(folder,meta,name)
    if (proof["input"]["raw"] != stamp["hash"] or proof["digest"] != fingerprint(proof["proof"])
            or proof["input"]["receipt"] != hash_file(folder/"receipts"/(name+".json"))):
        raise ValueError("proof changed")
    tasks = load_pool(timer.root,data,job[0],"train")
    return job, name, cfg, meta["identity"], tasks, info["raw"], stamp, proof["proof"]


def export(key, path, timer):
    if path.exists():
        raise ValueError("choose an unused schedule file")
    _,key,_,identity,_,raw,stamp,_ = lookup(key,timer)
    lessons = [r[:2] for r in raw["records"]]
    store(path,dict(key=key,identity=identity,lessons=lessons,checksum=fingerprint(lessons),
                    learning=stamp["learning"]),timer)
    print(key,len(lessons),"training starts. Original learning digest",stamp["learning"])


def reproduce(path,timer):
    material = read_json(path)
    job, key, cfg, identity, tasks, raw, stamp, _ = lookup(material["key"],timer)
    lessons = material["lessons"]
    if (identity != material["identity"] or key != material["key"] or fingerprint(lessons) != material["checksum"]
            or material["learning"] != stamp["learning"] or lessons != [r[:2] for r in raw["records"]]):
        raise ValueError("schedule is not the recorded course")
    _,seed,method,shared,_ = job
    timer.between()
    replay,_ = train(cfg,tasks,method,seed,shared,timer.check,schedule=lessons)
    if learning_digest(replay) != stamp["learning"]:
        raise ValueError("action history or Q values differ from the original")
    print(key,len(lessons),"lessons reproduced. Learning digest",stamp["learning"])


def explain(key,step,timer):
    job,key,cfg,_,tasks,raw,stamp,proof = lookup(key,timer)
    if not 0 <= step <= cfg["steps"] or step % cfg["stride"]:
        raise ValueError("use a training checkpoint from 0 to 40000 by 2000")
    print(key,"training checkpoint",step)
    if step == 0:
        print("Untrained. No lesson yet.")
        return
    idx = step // cfg["stride"]
    tick,b,chosen,reason,p,evidence = raw["decisions"][idx]
    print("Lesson started after", tick, "steps. Bucket",b+1,"draw probability",p)
    print("Index",chosen,"launch",tasks[b][chosen],"reason",reason)
    if job[2] == "live":
        print("Uniform proposal",evidence[1],"gate",evidence[2],"threshold",evidence[3])
        menu = proof["evidence"][idx]
        if menu:
            print("Opaque ID, visits for each action, priority cost and reason. First minimum wins.")
            for i,counts,value,cue in menu:
                print("*" if i==chosen else " ",i,counts,value,cue)
    elif job[2] == "yoked":
        print("Donor",stamp["donor"],"position",evidence[0]+1,"of",evidence[1])
    else:
        print("Recorded evidence",evidence)
