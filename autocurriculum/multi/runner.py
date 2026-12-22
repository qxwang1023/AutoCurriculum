"""One resumable training job at a time. No sealed evaluation routines."""
from datetime import datetime
import sys
from time import perf_counter

from ..codec import ROOT, atomic, canonical, fingerprint, hash_bytes, hash_file, read_json, write_json
from ..evaluation import evaluate
from ..runtime import Budget, checkpoint, exclusive, working_set_peak
from ..training import learning_digest
from .design import batch_key, jobs, load_pool, load_run, prepare, study
from .engine import train
from .storage import decode, encode


def paths(folder, key):
    return folder/"batches"/(key+".bin.gz"), folder/"receipts"/(key+".json")


def receipt(folder, meta, key):
    if key not in meta["jobs"]:
        raise ValueError("job not registered")
    file, marker = paths(folder,key)
    if not marker.is_file():
        return None
    stamp = read_json(marker)
    if (stamp["key"]!=key or stamp["identity"]!=meta["identity"] or not file.is_file()
        or stamp["hash"]!=hash_file(file)):
        raise ValueError("corrupt committed data " + key)
    return stamp


def load_batch(folder, meta, key, *, restore=False):
    stamp = receipt(folder,meta,key)
    if stamp is None:
        raise ValueError("missing training job " + key)
    data = decode(paths(folder,key)[0].read_bytes(), restore=restore)
    if restore and data["full"] and learning_digest(data["raw"])!=stamp["learning"]:
        raise ValueError("snapshot learning mismatch")
    return data, stamp


def execute(folder,cfg,meta,job,train_pool,dev_pool,timer,hook):
    started = perf_counter()
    split, seed, method = job
    key = batch_key(*job)
    raw, teacher_s = train(cfg,train_pool,method,seed,guard=timer.check)
    train_s = perf_counter()-started
    expected = learning_digest(raw)
    dev = evaluate(raw,dev_pool,guard=timer.check)
    blob = encode(raw,dev,keep=cfg["full"])
    info = decode(blob)
    saved = info["raw"]
    if (saved["steps"]!=cfg["steps"] or saved["records"]!=raw["records"] or dev!=info["dev"]
        or canonical(saved["decisions"])!=canonical(raw["decisions"])
        or (cfg["full"] and learning_digest(saved)!=expected)):
        raise ValueError("record round trip changed a result")
    timer.reserve(len(blob)+1024)
    timer.check()
    path, marker = paths(folder,key)
    atomic(path,blob)
    if hook:
        hook(key)
    timer.check()
    stamp = dict(key=key, identity=meta["identity"], hash=hash_bytes(blob), learning=expected,
                 decisions=fingerprint(raw["decisions"]), training_s=train_s, teacher_s=teacher_s,
                 seconds=perf_counter()-started, python=sys.version.split()[0], extra_steps=0,
                 steps=cfg["steps"], bytes=len(blob), peak_bytes=working_set_peak(),
                 finished=datetime.now().astimezone().isoformat(timespec="seconds"))
    write_json(marker,stamp)
    return stamp


def experiment(number, *, minutes=20, root=ROOT, start=None, resume=False, max_batches=None,
               hook=None, verbose=True):
    timer = Budget(minutes,root,start=start)
    timer.between()
    with exclusive(root):
        if 14 <= int(number) <= 33 and (root/"runs/040/manifest.json").exists():
            if not (root/"runs"/number/"manifest.json").exists():
                raise ValueError("selection has started, no new design runs")
        folder,cfg,meta = prepare(number, root, resume=resume)
        _,assignment = study(root)
        if cfg["stage"] == "confirmation":
            from .seal import confirm
            confirm(number, root, timer)
        command = f"python run.py multi train --run {number} --minutes 20 --resume"
        added = done = 0
        total = len(meta["jobs"])
        previous = None
        for job in jobs(cfg):
            timer.between()
            key = batch_key(*job)
            if receipt(folder,meta,key):
                done += 1
                continue
            if ((folder/"lock.json").exists() or (folder/"scores.json").exists()
                or (int(number)<40 and (root/"runs/040/manifest.json").exists())
                or (number=="040" and (root/"runs/041/manifest.json").exists())):
                raise ValueError("closed training phase")
            if max_batches is not None and added>=max_batches:
                break
            if previous!=job[0]:
                previous=job[0]
                train_pool=load_pool(root,assignment,previous,"train")
                dev_pool=load_pool(root,assignment,previous,"dev")
            stamp=execute(folder,cfg,meta,job,train_pool,dev_pool,timer,hook)
            added+=1
            done+=1
            checkpoint(root,command,number,key,done,total)
            if verbose and (added==1 or done==total or done%max(8,len(cfg["methods"])*2)==0):
                print(f"[{number} {done}/{total}] {key} batch={stamp['seconds']:.3f}s "
                      f"stored={stamp['bytes']/1024:.1f} KiB peak={(stamp['peak_bytes'] or 0)/1048576:.1f} MiB",flush=True)
        if verbose:
            print(f"{done}/{total} complete, {added} new, {done-added} reused, run={number}")
        return done


def export_schedule(number,key,file, *, root=ROOT):
    timer=Budget(2,root,allow_acceptance=True)
    timer.between()
    with exclusive(root):
        if file.exists():
            raise ValueError("choose an unused schedule filename")
        folder,cfg,meta=load_run(number,root)
        data,stamp=load_batch(folder,meta,key)
        schedule=[r[:2] for r in data["raw"]["records"]]
        write_json(file, dict(key=key,identity=meta["identity"],lessons=schedule,checksum=fingerprint(schedule),
                              learning=stamp["learning"]))
        return len(schedule)


def replay_schedule(number,file, *, root=ROOT):
    timer=Budget(2,root,allow_acceptance=True)
    timer.between()
    with exclusive(root):
        data=read_json(file)
        folder,cfg,meta=load_run(number,root)
        if data["identity"]!=meta["identity"] or fingerprint(data["lessons"])!=data["checksum"]:
            raise ValueError("different experiment or altered schedule")
        key=data["key"]
        stamp=receipt(folder,meta,key)
        split,seed,method=next(j for j in jobs(cfg) if batch_key(*j)==key)
        _,assignment=study(root)
        pool=load_pool(root,assignment,split,"train")
        raw,_=train(cfg,pool,method,seed,schedule=data["lessons"],guard=timer.check)
        result=learning_digest(raw)
        if result!=stamp["learning"] or result!=data["learning"]:
            raise ValueError("schedule failed to reproduce the student")
        return result
