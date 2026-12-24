"""Atomic dyad receipts and a separate, once-only score stage."""
from datetime import datetime
import gzip
import sys
from time import perf_counter

from ..codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from ..feedback.files import store
from ..precision.run import groups, label, paths
from ..runtime import checkpoint, working_set_peak
from .batches import check_rows, dyad
from .design import prepare
from .registration import load_pool
from .score import evaluate


def load(context, group):
    folder, cfg, _, meta, _ = context
    key = label(group)
    raw, marker = paths(folder, key)
    receipt = read_json(marker)
    n = len(cfg["order"])*2
    if (key not in meta["jobs"] or receipt["key"] != key or receipt["identity"] != meta["identity"]
            or receipt["steps"] != n*40000 or receipt["extra_steps"] != 0
            or receipt["hash"] != hash_file(raw) or receipt["bytes"] != raw.stat().st_size
            or len(receipt["costs"]) != n or not 0 < receipt["seconds"] < 165
            or any(not 0 <= b <= a <= c for a, b, c in receipt["costs"])):
        raise ValueError("invalid training receipt " + key)
    body = read_json(raw)
    if (body["key"] != key or body["identity"] != meta["identity"]
            or fingerprint(body["students"]) != receipt["digest"]):
        raise ValueError("unverified batch " + key)
    check_rows(cfg, group, body["students"])
    return body["students"], receipt


def persist(context, group, rows, costs, begin, timer, hook):
    folder, cfg, _, meta, _ = context
    key = label(group)
    raw, marker = paths(folder, key)
    check_rows(cfg, group, rows)
    body = dict(key=key, identity=meta["identity"], students=rows)
    payload = gzip.compress(canonical(body), compresslevel=7, mtime=0)
    store(raw, payload, timer)
    if hook:
        hook(key)
    if canonical(read_json(raw)) != canonical(body):
        raise ValueError("damaged write")
    stamp = dict(identity=meta["identity"], key=key, hash=hash_bytes(payload), digest=fingerprint(rows),
                 bytes=len(payload), steps=40000*len(rows), extra_steps=0, costs=costs,
                 seconds=perf_counter()-begin, peak_bytes=working_set_peak(), python=sys.version.split()[0],
                 finished=datetime.now().astimezone().isoformat(timespec="seconds"))
    timer.check()
    store(marker, stamp, timer)
    return stamp


def progress(timer, context, phase, key, done, new, text):
    _, cfg, _, meta, _ = context
    number = cfg["number"]
    op = phase if cfg["panel"] == "LH" else "develop"
    resume = " --resume" if op in ("train", "develop") else ""
    cmd = f"python run.py adapt {op} {number}{resume} --minutes 25"
    total = len(meta["jobs"])
    checkpoint(timer.root, cmd, number, phase+" "+key, done, total)
    if new == 1 or done % 12 == 0 or done == total:
        print(number, phase, f"{done}/{total}", new, "new", text, "series", timer.used_bytes, flush=True)


def train(timer, context, *, resume=False, limit=None, replay=None, hook=None):
    folder, cfg, data, meta, _ = context
    if replay and replay not in meta["jobs"]:
        raise ValueError("unknown replay ID")
    if not replay and not resume and ((folder/"batches").exists() or (folder/"receipts").exists()):
        raise ValueError("continue with --resume")
    frozen = any((folder/k).exists() for k in ("lock.json", "sealed", "scores.json", "results.json"))
    previous = None
    done = new = 0
    for group in groups(cfg):
        key = label(group)
        if replay and key != replay:
            continue
        timer.between()
        if not replay and paths(folder, key)[1].is_file():
            load(context, group)
            done += 1
            continue
        if not replay and frozen:
            raise ValueError("missing locked receipt " + key)
        if limit is not None and new >= limit:
            break
        if previous != group[0]:
            previous = group[0]
            tasks = load_pool(timer.root, data, previous, "train")
        begin = perf_counter()
        if replay:
            original, receipt = load(context, group)
        rows, costs = dyad(cfg, group, tasks, timer.check)
        if replay:
            if canonical(rows) != canonical(original):
                raise ValueError("replayed histories differ " + key)
            print("Replayed", len(rows), "students", key, receipt["digest"], flush=True)
            return True
        stamp = persist(context, group, rows, costs, begin, timer, hook)
        new += 1
        done += 1
        progress(timer, context, "train", key, done, new,
                 f"{stamp['bytes']} bytes {stamp['seconds']:.2f}s")
    print(cfg["number"], "training", done, "complete", new, "new", done-new, "reused", flush=True)
    return done


def lock(timer, context, *, create=False):
    folder, cfg, _, meta, _ = context
    path = folder / "lock.json"
    fresh = create and not path.is_file()
    if fresh and any((folder/k).exists() for k in ("sealed", "scores.json", "results.json")):
        raise ValueError("cannot replace an existing score lock")
    inventory = {}
    draws = students = 0
    for group in groups(cfg):
        timer.between()
        key = label(group)
        rows, _ = load(context, group)
        inventory[key] = hash_file(paths(folder, key)[1])
        draws += sum(sum(map(sum, r["draws"])) for r in rows)
        students += len(rows)
    if (set(meta["jobs"]) != set(inventory)
            or {p.stem for p in (folder/"receipts").glob("*.json")} != set(inventory)
            or {p.name[:-8] for p in (folder/"batches").glob("*.json.gz")} != set(inventory)):
        raise ValueError("unexpected or missing dyad")
    proof = dict(manifest=hash_file(folder/"manifest.json"), files=inventory, draws=draws,
                 steps=40000*students, extra_steps=0, students=students, frames=21*students)
    proof["digest"] = fingerprint(proof)
    sha = store(path, proof, timer, create=fresh)
    if create:
        print(cfg["number"], "lock", sha, students, "students", proof["steps"], "steps", flush=True)
    return proof, sha


def score_path(folder, key):
    return folder / "sealed" / (key + ".json.gz")


def read_scores(path, digest, key, cfg, group, expected=None):
    if expected is not None and hash_file(path) != expected:
        raise ValueError("score hash mismatch " + key)
    body = read_json(path)
    results = body["results"]
    if (body["key"] != key or body["lock"] != digest or body["digest"] != fingerprint(results)
            or [(r["method"], r["seed"]) for r in results] != [(m, s) for m in cfg["order"] for s in group[1:]]
            or any(bool(r["shift"]) != (cfg["panel"] == "LH") for r in results)
            or any(list(map(len, r["b5"])) != ([35]*21 if cfg["panel"] == "LH" else []) for r in results)):
        raise ValueError("invalid outcome file " + key)
    return results


def score(timer, context, *, limit=None, locked=None):
    folder, cfg, data, meta, _ = context
    proof, digest = locked if locked is not None else lock(timer, context)
    index = folder / "scores.json"
    done = read_json(index) if index.is_file() else None
    if done is not None and (done["lock"] != digest or set(done["files"]) != set(meta["jobs"])):
        raise ValueError("score registration changed")
    if done is None and (folder/"results.json").exists():
        raise ValueError("lost score inventory")
    files = {}
    previous = shift = None
    role = "sealed" if cfg["panel"] == "LH" else "dev"
    new = 0
    for group in groups(cfg):
        timer.between()
        key = label(group)
        path = score_path(folder, key)
        if path.is_file():
            read_scores(path, digest, key, cfg, group, done["files"][key] if done is not None else None)
            files[key] = hash_file(path)
            continue
        if done is not None:
            raise ValueError("lost scored observations " + key)
        if limit is not None and new >= limit:
            break
        if group[0] != previous:
            previous = group[0]
            held = load_pool(timer.root, data, previous, role)
            if role == "sealed" and shift is None:
                shift = load_pool(timer.root, data, previous, "shift")
        if proof["files"][key] != hash_file(paths(folder, key)[1]):
            raise ValueError("receipt changed after lock")
        students, _ = load(context, group)
        results = [evaluate(row, cfg["arms"][row["method"]]["fuel"], held, timer.check, shift)
                   for row in students]
        body = dict(key=key, lock=digest, results=results, digest=fingerprint(results))
        blob = gzip.compress(canonical(body), compresslevel=7, mtime=0)
        files[key] = store(path, blob, timer)
        read_scores(path, digest, key, cfg, group, files[key])
        new += 1
        progress(timer, context, "score", key, len(files), new, f"{len(blob)} bytes")
    if set(files) == set(meta["jobs"]):
        timer.between()
        if {p.name[:-8] for p in (folder/"sealed").glob("*.json.gz")} != set(meta["jobs"]):
            raise ValueError("unexpected scored dyad")
        sha = store(index, dict(lock=digest, files=files), timer, create=done is None)
        print(cfg["number"], role, "scores", sha, proof["students"], "students", new, "new", flush=True)
    return len(files)


def develop(timer, number, *, resume=False, limit=None):
    if number == "1042":
        raise ValueError("LH requires separate preparation, training, lock and scoring")
    context = prepare(timer, number, create=True)
    n = train(timer, context, resume=resume, limit=limit)
    if n == len(context[3]["jobs"]):
        locked = lock(timer, context, create=True)
        score(timer, context, locked=locked)
        from .summaries import save
        return save(timer, context)
