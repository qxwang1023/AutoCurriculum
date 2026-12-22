"""Freeze every input before a single pass over confirmatory starts."""
from datetime import datetime
import gzip
from pathlib import Path

from ..codec import (ROOT, atomic, canonical, fingerprint, hash_bytes, hash_file,
                     read_json, source_id, write_json)
from ..evaluation import score as evaluate_bucket_groups
from ..runtime import Budget, checkpoint, exclusive
from ..student import Student
from .audit import proof_file, proof_signature
from .design import ASSIGNMENTS, batch_key, file_hash, jobs, load_pool, load_run, plan, study
from .runner import load_batch, receipt
from .selection import choose

# For illustration only. Select by rank before inspecting outcomes.
# B1 and B3 have a median example. B5 has six evenly spaced examples.
REPLAY_RANKS = (1, 0, 1, 0, 6)
MODULES = ("audit", "design", "development", "engine", "inference", "runner",
           "seal", "selection", "storage", "tables")


def preflight(meta, decision, registration):
    folder = Path(__file__).parent
    return dict(identity=meta["identity"], decision=fingerprint(decision),
                methods=meta["source"], analysis=registration["confirmation"],
                baseline=source_id("audit", "batches", "evaluation", "metrics", "student", "world"),
                modules={m:file_hash(folder/(m+".py")) for m in MODULES},
                replay_counts=list(REPLAY_RANKS))


def register_analysis(folder, meta, decision, registration):
    spec = preflight(meta, decision, registration)
    path = folder/"preflight.json"
    if path.is_file():
        if read_json(path) != spec:
            raise ValueError("pre-committed analysis changed")
    elif any((folder/k).exists() for k in ("batches","receipts","lock.json","sealed")):
        raise ValueError("analysis must precede training")
    else:
        write_json(path, spec, pretty=True)
    return spec


def confirm(number, root, timer):
    reg, assignment = study(root)
    if number != reg["study_run"]:
        raise ValueError("only the registered confirmation run may use sealed inputs")
    folder, cfg, meta = load_run(number, root)
    decision = read_json(folder/"decision.json")
    spec = read_json(folder/"preflight.json")
    if (decision != choose(root,timer) or cfg != plan(number,root,decision=decision)
        or spec != preflight(meta,decision,reg)):
        raise ValueError("the analysis, training or model selection plan changed")
    return folder, cfg, meta, assignment


def verify_proofs(folder, cfg, meta, timer):
    index = read_json(folder/"audit.json")
    n = len(meta["jobs"])
    frames = cfg["steps"]//cfg["stride"] + 1
    if (index["identity"] != meta["identity"] or set(index["files"]) != set(meta["jobs"])
        or index["total_steps"] != n*cfg["steps"] or index["extra_steps"] or index["frames"] != frames*n):
        raise ValueError("incomplete or inconsistent audit")
    lessons = 0
    for key in meta["jobs"]:
        timer.between()
        stamp = receipt(folder,meta,key)
        path = proof_file(folder,key)
        if (not stamp or stamp["steps"] != cfg["steps"] or stamp["extra_steps"] or
                index["files"][key] != hash_file(path)):
            raise ValueError("invalid receipt or proof " + key)
        item = read_json(path)
        proof = item["proof"]
        if (item["input"] != proof_signature(folder,meta,key,stamp) or
            item["digest"] != fingerprint(proof) or proof["steps"] != cfg["steps"]
            or proof["frames"] != frames or proof["censored"] not in (0,1)):
            raise ValueError("audit provenance changed " + key)
        lessons += proof["lessons"]
    if lessons != index["lessons"]:
        raise ValueError("incorrect training totals")


def material(root, folder, cfg, meta, assignment, timer):
    verify_proofs(folder,cfg,meta,timer)
    base = root/"runs"/ASSIGNMENTS/"inputs"
    for split in cfg["splits"]:
        timer.between()
        for name, digest in assignment["splits"][split]["files"].items():
            if hash_file(base/split/(name+".json")) != digest:
                raise ValueError("input does not match registered digest")
    if hash_file(base/"shift.json") != assignment["shift"]:
        raise ValueError("shift input changed")
    names = ("audit","config","decision","manifest","preflight")
    return dict(identity=meta["identity"],assignment=assignment["identity"],
                hashes={name:hash_file(folder/(name+".json")) for name in names})


def checked_lock(number,root,timer):
    if not (root/"runs"/number/"lock.json").is_file():
        raise ValueError("training must be locked before scoring")
    folder,cfg,meta,assignment = confirm(number,root,timer)
    stamp = read_json(folder/"lock.json")
    body = material(root,folder,cfg,meta,assignment,timer)
    if (stamp["input"] != body or stamp["digest"] != fingerprint(body)
        or datetime.fromisoformat(stamp["time"]).utcoffset() is None):
        raise ValueError("sealed evidence or lock changed")
    return folder,cfg,meta,assignment,hash_file(folder/"lock.json")


def lock(number,minutes=20,*,root=ROOT,start=None):
    timer = Budget(minutes,root,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(root):
        if (root/"runs"/number/"lock.json").exists():
            folder,_,_,_,digest = checked_lock(number,root,timer)
        else:
            folder,cfg,meta,assignment = confirm(number,root,timer)
            if (folder/"sealed").exists() or (folder/"scores.json").exists():
                raise ValueError("scores already exist without a lock")
            body = material(root,folder,cfg,meta,assignment,timer)
            timer.check()
            stamp = dict(input=body,digest=fingerprint(body),time=datetime.now().astimezone().isoformat())
            digest = write_json(folder/"lock.json",stamp,pretty=True)
        print("Verified lock",digest)
        return digest


def replay_ranks(sizes):
    def ranks(n,k):
        if k == 1:
            return [n//2]
        return [i*(n-1)//(k-1) for i in range(k)]
    return [(b,i) for b,(n,k) in enumerate(zip(sizes,REPLAY_RANKS,strict=True))
            for i in ranks(n,min(n,k))]


def once(raw, held, shift, guard):
    """Retain endpoint actions and selected earlier paths from the very same pass."""
    ranks = replay_ranks(list(map(len,held)))
    rows, examples = [], []
    last = raw["snapshots"][-1]
    for frame in raw["snapshots"]:
        guard()
        model = Student.restore(frame["q"],raw.get("encoding","width3"))
        traces = []
        bits = evaluate_bucket_groups(model,held,traces=traces)
        row = dict(step=frame["step"],label=frame["label"],bits=bits)
        examples.append([traces[b][i] for b,i in ranks])
        if frame is last:
            row["traces"] = traces
        rows.append(row)
    guard()
    traces = []
    bits = evaluate_bucket_groups(model,shift,traces=traces)
    return dict(curve=rows,shift=dict(step=last["step"],label=last["label"],bits=bits,traces=traces),
                examples=examples)


def result_file(folder,key):
    return folder/"sealed"/(key+".json.gz")


def saved(folder,key,lock_hash,expected=None):
    path = result_file(folder,key)
    if not path.is_file() or (expected is not None and expected != hash_file(path)):
        raise ValueError("missing or altered score " + key)
    item = read_json(path)
    if item["key"] != key or item["lock"] != lock_hash or item["digest"] != fingerprint(item["data"]):
        raise ValueError("score does not match the lock " + key)
    return item["data"]


def score(number,minutes=20,*,root=ROOT,start=None,max_batches=None,verbose=True):
    timer = Budget(minutes,root,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(root):
        folder,cfg,meta,assignment,digest = checked_lock(number,root,timer)
        index = folder/"scores.json"
        completed = read_json(index) if index.exists() else None
        n = len(meta["jobs"])
        if completed is not None and (completed["lock"] != digest or set(completed["files"]) != set(meta["jobs"])):
            raise ValueError("invalid completed scoring roster")
        files = {}
        previous = shift = None
        new = 0
        command = f"python run.py multi score --run {number} --minutes 20"
        for i,job in enumerate(jobs(cfg),1):
            timer.between()
            key = batch_key(*job)
            path = result_file(folder,key)
            if path.exists() or completed is not None:
                saved(folder,key,digest,completed["files"][key] if completed else None)
                files[key] = hash_file(path)
            else:
                if max_batches is not None and new >= max_batches:
                    return None
                if shift is None:
                    shift = load_pool(root,assignment,None,"shift")
                if previous != job[0]:
                    previous = job[0]
                    held = load_pool(root,assignment,previous,"sealed")
                info,_ = load_batch(folder,meta,key,restore=True)
                if not info["full"]:
                    raise ValueError("cannot score without full snapshots")
                data = once(info["raw"],held,shift,timer.check)
                item = dict(key=key,lock=digest,data=data,digest=fingerprint(data))
                blob = gzip.compress(canonical(item)+b"\n",compresslevel=5,mtime=0)
                timer.reserve(len(blob))
                timer.check()
                atomic(path,blob)
                files[key] = hash_bytes(blob)
                new += 1
                checkpoint(root,command,number,"score "+key,i,n)
            if verbose and i%56 == 0:
                print(f"Stored {i}/{n} sealed jobs, {new} new",flush=True)
        record = dict(lock=digest,files=files)
        if completed is None:
            timer.reserve(len(canonical(record))+1)
            timer.check()
            write_json(index,record)
        elif record != completed:
            raise ValueError("sealed score index changed")
        if verbose:
            print(f"Scored {n} jobs, {new} new, {n-new} reused")
        return record
