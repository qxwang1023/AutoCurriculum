"""Freeze complete inputs, then score each frozen job once, entirely offline."""
from datetime import datetime

from .batches import code_id, load_manifest, load_pool, paths, receipt_for, run_path
from .codec import ROOT, fingerprint, hash_file, read_json, source_id, write_json
from .evaluation import evaluate
from .runtime import Budget, checkpoint, exclusive
from .snapshots import read_raw
from .training import learning_digest


def lock_material(folder, root, budget):
    meta, config = load_manifest(folder)
    if meta["code"] != code_id():
        raise ValueError("changed experiment source")
    for name, digest in meta["pools"].items():
        if hash_file(folder/"inputs"/(name+".json")) != digest:
            raise ValueError("input mismatch: " + name)
    committed = {}
    for key in meta["jobs"]:
        budget.check()
        rec = receipt_for(folder, meta, key)
        if not rec:
            raise ValueError("incomplete training, missing " + key)
        committed[key] = {k: rec[k] for k in ("raw", "dev", "learning")}
    return dict(identity=meta["identity"], files=committed, pools=meta["pools"],
                methods=config["methods"], seeds=config["seeds"], variants=config["variants"],
                protocol=hash_file(root/"docs/protocol.md"),
                scoring=source_id("metrics", "evaluation", "sealed"))


def lock_run(number, minutes, *, root=ROOT, start=None):
    folder = run_path(number, root)
    timer = Budget(minutes, root, start=start)
    timer.between()
    with exclusive(root):
        body = lock_material(folder, root, timer)
        path = folder/"lock.json"
        if path.exists():
            previous = read_json(path)
            if body != previous["material"] or fingerprint(body) != previous["digest"]:
                raise ValueError("existing lock differs")
            return previous["digest"]
        if (folder/"sealed").exists():
            raise ValueError("refusing to lock over existing scores")
        stamp = dict(material=body, digest=fingerprint(body),
                     locked_at=datetime.now().astimezone().isoformat(timespec="seconds"))
        write_json(path, stamp, pretty=True)
        return stamp["digest"]


def read_lock(folder, meta):
    lock = read_json(folder/"lock.json")
    if lock["digest"] != fingerprint(lock["material"]) or lock["material"]["identity"] != meta["identity"]:
        raise ValueError("invalid run lock")
    return lock


def read_score(folder, key, lock):
    if key not in lock["material"]["files"]:
        raise ValueError("unregistered job")
    path = folder/"sealed"/(key+".json.gz")
    data = read_json(path)
    if (data["key"] != key or data["lock"] != lock["digest"] or
            data["digest"] != fingerprint(data["results"])):
        raise ValueError("score integrity mismatch: " + key)
    return data["results"]


def complete_scores(folder, meta, lock):
    completion = read_json(folder/"scores.json")
    if completion["lock"] != lock["digest"] or set(completion["files"]) != set(meta["jobs"]):
        raise ValueError("incomplete score index")
    for key, h in completion["files"].items():
        if hash_file(folder/"sealed"/(key+".json.gz")) != h:
            raise ValueError("changed score file: " + key)
    return completion


def score_run(number, minutes, *, root=ROOT, start=None, max_batches=None, verbose=True):
    folder = run_path(number, root)
    timer = Budget(minutes, root, start=start)
    timer.between()
    with exclusive(root):
        meta, config = load_manifest(folder)
        lock = read_lock(folder, meta)
        if lock_material(folder, root, timer) != lock["material"]:
            raise ValueError("frozen inputs, method or evaluation changed")
        if (folder/"scores.json").is_file():
            complete_scores(folder, meta, lock)
            if verbose:
                print("All sealed scores verified. No rollouts repeated.")
            return 0
        groups = load_pool(folder, meta, "sealed")
        shift = load_pool(folder, meta, "shift")
        hashes, n, added = {}, len(meta["jobs"]), 0
        cmd = f"python run.py score --run {number} --minutes 20"
        for idx, key in enumerate(meta["jobs"], 1):
            timer.between()
            dest = folder/"sealed"/(key+".json.gz")
            if dest.exists():
                read_score(folder, key, lock)
                hashes[key] = hash_file(dest)
                continue
            if max_batches is not None and added >= max_batches:
                return added
            raw = read_raw(paths(folder, key)[0])
            if learning_digest(raw) != lock["material"]["files"][key]["learning"]:
                raise ValueError("decoded snapshot mismatch: " + key)
            base = raw["variant"] == "base"
            results = dict(curve=evaluate(raw, groups, guard=timer.check, record_end=base))
            if base:
                results["shift"] = evaluate(raw, shift, last_only=True, guard=timer.check)[0]
            timer.check()
            stored = dict(key=key, lock=lock["digest"], results=results, digest=fingerprint(results))
            timer.reserve(65536)
            hashes[key] = write_json(dest, stored)
            added += 1
            checkpoint(root, cmd, number, "score " + key, idx, n)
            if verbose and (idx == n or idx % 10 == 0 or idx == 1):
                print(f"[{number} {idx}/{n}] offline scoring {key}", flush=True)
        timer.check()
        write_json(folder/"scores.json", dict(lock=lock["digest"], files=hashes,
                   completed_at=datetime.now().astimezone().isoformat(timespec="seconds")), pretty=True)
        return added
