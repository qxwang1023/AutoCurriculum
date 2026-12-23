"""Compact, deterministic development dyads. Confirmation never uses these files."""
from collections import Counter
from datetime import datetime
import gzip
import json
import sys
from time import perf_counter

from ..codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from ..feedback.engine import train
from ..feedback.files import store
from ..feedback.measure import evaluate
from ..feedback.metrics import peer_match
from ..metrics import training_stats
from ..multi.design import batch_key
from ..multi.failure import step_counts
from ..multi.storage import signatures
from ..runtime import checkpoint, working_set_peak
from ..training import learning_digest
from .plan import batches, manifest
from .registration import load_pool


def capture(cfg,raw,probes,guard):
    training=training_stats(raw,cfg)
    measurement=evaluate(cfg,raw,probes,guard)
    final=measurement["curve"][-1]["paths"]
    errors=[dict(e,path=final[e["b"]][e["i"]]) for e in measurement["errors"]]
    series=[frame["bits"] for frame in measurement["curve"]]
    lessons=raw["records"]
    paid=step_counts(lessons,cfg["steps"],cfg["stride"])
    tail,starts=[Counter() for _ in range(5)],[set() for _ in range(5)]
    elapsed=0
    for b,i,a,_ in lessons:
        starts[b].add(i)
        if elapsed>=cfg["steps"]*3//4:
            tail[b][i]+=1
        elapsed+=len(a)
    effective=[sum(x.values())**2/sum(v*v for v in x.values()) if x else 0. for x in tail]
    return dict(seed=raw["seed"],method=raw["method"],steps=raw["steps"],series=series,errors=errors,
                learning=learning_digest(raw),decisions=fingerprint(raw["decisions"]),
                actions=fingerprint(lessons),q=signatures(raw),paid=paid,draws=training["starts"],
                wins=training["wins"],episodes=training["episodes"],length=training["length"],
                distinct=list(map(len,starts)),effective=effective)


def dyad(cfg,group,train_pool,dev,timer,observer=None):
    if cfg["stage"] not in ("U","W","Y"):
        raise ValueError("development probes only")
    split,first,second=group
    tapes,items,costs={},{},[]
    for method in cfg["order"]:
        arm=cfg["arms"][method]
        items[method]=[]
        for seed,partner in ((first,second),(second,first)):
            timer.check()
            start=perf_counter()
            tape=tapes.pop((arm["donor"],partner)) if arm["mode"]=="yoked" else None
            note=observer(method,seed) if observer else None
            raw,teacher=train(cfg,train_pool,method,seed,first,timer.check,tape=tape,watch=note)
            training=perf_counter()-start
            info=capture(cfg,raw,dev,timer.check)
            sequence=[rec[:2] for rec in raw["records"]]
            info["tape"]=fingerprint(sequence)
            if arm["mode"]=="live":
                tapes[method,seed]=sequence
            elif tape is not None:
                info["donor"]=partner
                info["donor_tape"]=fingerprint(tape)
                info["matching"]=peer_match(tape,sequence)
            items[method].append(info)
            costs.append([method,seed,training,teacher,perf_counter()-start])
    if tapes:
        raise ValueError("unassigned donor")
    return dict(split=split,first=first,second=second,items=items),costs


def paths(folder,key):
    return folder/"batches"/(key+".json.gz"),folder/"receipts"/(key+".json")


def load(folder,meta,key):
    blob,stamp=paths(folder,key)
    if key not in meta["jobs"]:
        raise ValueError("unregistered development pair")
    record=read_json(stamp)
    if (record["identity"]!=meta["identity"] or record["key"]!=key or
            record["hash"]!=hash_file(blob) or record["extra_steps"]!=0):
        raise ValueError("corrupt development pair "+key)
    content=read_json(blob)
    if (content["identity"]!=meta["identity"] or content["key"]!=key or
            record["digest"]!=fingerprint(content["data"])):
        raise ValueError("pair data changed "+key)
    return content["data"],record


def run(number,timer,*,resume=False,limit=None,replay=None,hook=None):
    if not number.isascii() or not number.isdigit() or len(number)!=3 or number>="121":
        raise ValueError("expected development run")
    folder,cfg,meta,data=manifest(number,timer,create=not replay)
    if cfg["stage"] not in ("U","W","Y"):
        raise ValueError("development only")
    if replay and replay not in meta["jobs"]:
        raise ValueError("use a registered paired batch ID")
    if cfg["stage"] in ("W","Y"):
        from .selection import check_panel
        check_panel(folder,cfg,timer)
    if not resume and not replay and (folder/"receipts").exists():
        raise ValueError("use --resume to reuse recorded batches")
    previous=None
    total=len(meta["jobs"])
    new=done=0
    for group in batches(cfg):
        key=batch_key(*group)
        if replay and key!=replay:
            continue
        timer.between()
        path,marker=paths(folder,key)
        if marker.exists() and not replay:
            load(folder,meta,key)
            done+=1
            continue
        if (folder/"results.json").exists() and not replay:
            raise ValueError("cannot replace a completed batch")
        if limit is not None and new>=limit:
            break
        if previous!=group[0]:
            previous=group[0]
            tasks=load_pool(timer.root,data,previous,"train")
            dev=load_pool(timer.root,data,previous,"dev")
        start=perf_counter()
        obj,costs=dyad(cfg,group,tasks,dev,timer)
        if replay:
            recorded,_=load(folder,meta,key)
            if canonical(obj)!=canonical(recorded):
                raise ValueError("regeneration mismatch")
            print("Reproduced",number,key,fingerprint(recorded),flush=True)
            return True
        entry=dict(key=key,identity=meta["identity"],data=obj)
        payload=gzip.compress(canonical(entry),compresslevel=6,mtime=0)
        if canonical(json.loads(gzip.decompress(payload)))!=canonical(entry):
            raise ValueError("pair serialization failed")
        store(path,payload,timer)
        if hook:
            hook(key)
        elapsed=perf_counter()-start
        stamp=dict(key=key,identity=meta["identity"],hash=hash_bytes(payload),digest=fingerprint(obj),
                   costs=costs,bytes=len(payload),seconds=elapsed,steps=cfg["steps"]*len(costs),
                   extra_steps=0,python=sys.version.split()[0],peak_bytes=working_set_peak(),
                   finished=datetime.now().astimezone().isoformat(timespec="seconds"))
        store(marker,stamp,timer)
        new+=1
        done+=1
        checkpoint(timer.root,f"python run.py practice train --run {number} --minutes 15 --resume",
                   number,key,done,total)
        if new==1 or done%8==0 or done==total:
            print(f"{number} {done}/{total} {key} {len(payload)} bytes {elapsed:.2f}s "
                  f"peak {(stamp['peak_bytes'] or 0)/2**20:.1f} MiB",flush=True)
    print(number,done,"pairs,",new,"new,",done-new,"reused",flush=True)
    return done
