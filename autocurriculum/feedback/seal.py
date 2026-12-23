"""Bind the analysis, then audit, lock, and score the T roster exactly once."""
from datetime import datetime
import gzip
import json
from pathlib import Path

from ..codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from ..multi.design import batch_key
from ..multi.runner import load_batch, paths
from ..runtime import checkpoint
from .assign import pool, registered
from .files import checked, store
from .measure import evaluate
from .plan import study, subjects
from .restore import materialize
from .runner import donor_key, get_tape, validate_stamp
from .select import verify_decision
from .witness import inspect

NUMBER = "081"


def sources():
    here = Path(__file__).resolve().parent
    names = ("assign","files","plan","select","develop","engine","classroom","learner","measure",
             "metrics","witness","restore","runner","seal","inference","rule_support","rule_actions",
             "rule_phase","rule_recent","rule_credit")
    paths = [here/(n+".py") for n in names]
    paths.extend(here.parent/(n+".py") for n in ("metrics","runtime","multi/runner","multi/design"))
    return {p.relative_to(here.parent).as_posix():hash_file(p) for p in paths}


def verify_preflight(folder, cfg, meta, timer, *, create=False):
    if cfg["number"] != NUMBER or cfg["stage"] != "confirmation":
        raise ValueError("not the registered confirmation")
    verify_decision(folder,cfg,timer)
    plan,data,_ = registered(timer.root)
    body = dict(registration=data["identity"], roster=meta["identity"], analysis=plan["analysis"],
                primary=plan["primary"], gates=plan["match"], decision=fingerprint(cfg["binding"]),
                source=sources())
    if any((folder/n).exists() for n in ("batches","receipts","checks","lock.json","scores.json")):
        create = False
    return store(folder/"preflight.json", body, timer, create=create)


def note(timer,phase,key,completed,total):
    checkpoint(timer.root,f"python run.py feedback {phase} --run {NUMBER} --minutes 25",
               NUMBER,phase+" "+key,completed,total)


def proof_path(folder,key):
    return folder/"checks"/(key+".json")


def proof_input(folder,meta,key,receipt):
    file, marker = paths(folder,key)
    if not marker.is_file() or not file.is_file() or hash_file(file) != receipt["hash"]:
        raise ValueError("missing or damaged training record "+key)
    return dict(roster=meta["identity"],key=key,raw=receipt["hash"],receipt=hash_file(marker))


def read_proof(folder, meta, key, *, expected=None):
    marker = paths(folder,key)[1]
    record = read_json(marker)
    path = proof_path(folder,key)
    obj = checked(path,expected) if expected else read_json(path)
    if (obj["input"] != proof_input(folder,meta,key,record)
            or fingerprint(obj["proof"]) != obj["digest"]):
        raise ValueError("stale or damaged proof "+key)
    return obj["proof"]


def prove_job(folder,cfg,meta,job,tasks,timer):
    key = batch_key(*job[:3])
    info, stamp = load_batch(folder,meta,key)
    if info["dev"] is not None:
        raise ValueError("confirmation job contains early measurements")
    donor = donor_key(cfg,job)
    tape = get_tape(folder,meta,donor)
    validate_stamp(meta,key,stamp,cfg,donor,fingerprint(tape) if tape else None)
    link = proof_input(folder,meta,key,stamp)
    proof = inspect(cfg,job,info,stamp,tasks,tape,timer.check)
    store(proof_path(folder,key),dict(input=link,proof=proof,digest=fingerprint(proof)),timer)
    return proof


def audit(folder,cfg,meta,data,timer,limit=None):
    summary = folder/"audit.json"
    complete = summary.is_file()
    if not complete and any((folder/k).exists() for k in ("lock.json","sealed","scores.json")):
        raise ValueError("no audit for locked work")
    files = {}
    previous = None
    pending = 0
    total = len(meta["jobs"])
    steps = draws = frames = 0
    if not all(paths(folder,key)[1].is_file() for key in meta["jobs"]):
        raise ValueError("all training receipts required before audit")
    for n,job in enumerate(subjects(cfg),1):
        timer.between()
        key = batch_key(*job[:3])
        path = proof_path(folder,key)
        if path.is_file():
            proof = read_proof(folder,meta,key)
        elif complete:
            raise ValueError("lost audited record "+key)
        elif limit is not None and pending >= limit:
            print(n-1, "verified, repeat audit to continue")
            return None
        else:
            if job[0] != previous:
                previous = job[0]
                tasks = pool(timer.root,data,previous,"train")
            proof = prove_job(folder,cfg,meta,job,tasks,timer)
            pending += 1
            note(timer,"audit",key,n,total)
        files[key] = hash_file(path)
        steps += proof["steps"]
        frames += proof["frames"]
        draws += proof["counts"]["draws"]
        if n == 1 or n % 80 == 0 or n == total:
            print(f"Audit {n}/{total}, {pending} new",flush=True)
    if (set(files) != set(meta["jobs"]) or steps != cfg["steps"]*total or
            frames != (cfg["steps"]//cfg["stride"]+1)*total):
        raise ValueError("incomplete confirmation audit")
    result = dict(roster=meta["identity"],steps=steps,draws=draws,frames=frames,
                  extra_steps=0,files=files)
    print("Audit index",store(summary,result,timer,create=not complete),steps,"steps",frames,"frames",flush=True)
    return result


def verify_audit(folder,meta,timer):
    result = read_json(folder/"audit.json")
    if result["roster"] != meta["identity"] or set(result["files"]) != set(meta["jobs"]):
        raise ValueError("different training audit roster")
    count = dict(steps=0,draws=0,frames=0)
    for key in meta["jobs"]:
        timer.between()
        proof = read_proof(folder,meta,key,expected=result["files"][key])
        count["steps"] += proof["steps"]
        count["frames"] += proof["frames"]
        count["draws"] += proof["counts"]["draws"]
    if any(result[k] != v for k,v in count.items()) or result["extra_steps"] != 0:
        raise ValueError("incorrect audit totals")
    return result


def lock(folder,cfg,meta,timer,*,create=False):
    path = folder/"lock.json"
    if not path.is_file() and (not create or (folder/"sealed").exists() or (folder/"scores.json").exists()):
        raise ValueError("need a lock before any scoring")
    verify_preflight(folder,cfg,meta,timer)
    verify_audit(folder,meta,timer)
    link = {k:hash_file(folder/(k+".json")) for k in ("config","manifest","decision","preflight","audit")}
    if not path.is_file():
        timer.between()
        moment = datetime.now().astimezone().isoformat(timespec="seconds")
        store(path,dict(input=link,created=moment,digest=fingerprint(link)),timer)
    obj = read_json(path)
    if (obj["input"] != link or obj["digest"] != fingerprint(link)
            or datetime.fromisoformat(obj["created"]).utcoffset() is None):
        raise ValueError("confirmation lock changed")
    return hash_file(path)


def scored_path(folder,key):
    return folder/"sealed"/(key+".json.gz")


def saved(folder,key,seal,*,expected=None):
    blob = scored_path(folder,key).read_bytes()
    if expected and hash_bytes(blob) != expected:
        raise ValueError("archived score hash mismatch "+key)
    obj = json.loads(gzip.decompress(blob))
    if (obj["key"] != key or obj["lock"] != seal
            or obj["digest"] != fingerprint(obj["result"])):
        raise ValueError("unbound confirmation result "+key)
    return obj["result"]


def score(folder,cfg,meta,data,timer,limit=None):
    seal = lock(folder,cfg,meta,timer)
    path = folder/"scores.json"
    index = read_json(path) if path.is_file() else None
    if index is not None and (index["lock"] != seal or set(index["files"]) != set(meta["jobs"])):
        raise ValueError("incomplete or incorrect score index")
    files = {}
    previous = None
    total = len(meta["jobs"])
    new = 0
    for n,job in enumerate(subjects(cfg),1):
        timer.between()
        key = batch_key(*job[:3])
        dest = scored_path(folder,key)
        if dest.is_file():
            saved(folder,key,seal,expected=index["files"][key] if index else None)
        elif index is not None:
            raise ValueError("missing committed result "+key)
        elif limit is not None and new >= limit:
            print(n-1,"completed scores. Repeat score to continue.")
            return None
        else:
            if previous != job[0]:
                previous = job[0]
                tasks = pool(timer.root,data,previous,"train")
                groups = pool(timer.root,data,previous,"sealed")
                shift = pool(timer.root,data,previous,"shift")
            info,stamp = load_batch(folder,meta,key)
            raw = materialize(cfg,tasks,info,stamp,timer.check)
            result = evaluate(cfg,raw,groups,timer.check,shift=shift,keep=True)
            entry = dict(key=key,lock=seal,result=result,digest=fingerprint(result))
            payload = gzip.compress(canonical(entry),compresslevel=5,mtime=0)
            store(dest,payload,timer)
            new += 1
            note(timer,"score",key,n,total)
        files[key] = hash_file(dest)
        if n == 1 or n % 80 == 0 or n == total:
            print(f"Score {n}/{total}, {new} new",flush=True)
    if set(files) != set(meta["jobs"]):
        raise ValueError("partial register")
    body = dict(lock=seal,files=files)
    print("Score index",store(path,body,timer,create=index is None),len(files),"records",flush=True)
    return body


def run(phase, number, timer, limit=None):
    if number != NUMBER:
        raise ValueError("only 081 is a confirmation panel")
    folder,cfg,meta,data = study(number,timer)
    verify_preflight(folder,cfg,meta,timer)
    if phase == "audit":
        return audit(folder,cfg,meta,data,timer,limit)
    if phase == "lock":
        print("Confirmation lock",lock(folder,cfg,meta,timer,create=True))
        return
    if phase == "score":
        return score(folder,cfg,meta,data,timer,limit)
    raise ValueError("unexpected phase")
