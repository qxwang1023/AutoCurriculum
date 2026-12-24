"""Atomic W training batches, a complete inventory lock and independent sealed scores."""
from datetime import datetime
import gzip
from time import perf_counter

from ..adapt.run import read_scores, score_path
from ..adapt.score import evaluate
from ..codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from ..feedback.files import store
from ..precision.run import groups, label, paths
from ..runtime import checkpoint, working_set_peak
from .exchange import make_pair, validate
from .registration import pools


def load(context, group):
    folder, cfg, _, meta, _ = context
    key = label(group)
    raw, path = paths(folder, key)
    receipt = read_json(path)
    size = 2*len(cfg["order"])
    if (key not in meta["jobs"] or receipt["key"] != key or receipt["identity"] != meta["identity"]
            or receipt["steps"] != cfg["steps"]*size or receipt["extra_steps"] != 0
            or receipt["hash"] != hash_file(raw) or receipt["bytes"] != raw.stat().st_size
            or len(receipt["costs"]) != size or not 0 < receipt["seconds"] < 165
            or any(not 0 <= b <= a <= c for a, b, c in receipt["costs"])):
        raise ValueError("invalid W batch " + key)
    data = read_json(raw)
    if (data["key"] != key or data["identity"] != meta["identity"]
            or fingerprint(data["students"]) != receipt["digest"]):
        raise ValueError("invalid W data " + key)
    validate(cfg, group, data["students"])
    return data["students"], receipt


def progress(timer, phase, key, done, count, detail):
    flag = " --resume" if phase == "train" else ""
    cmd = f"python run.py window {phase}{flag} --minutes 25"
    checkpoint(timer.root, cmd, "1051", phase+" "+key, done, 288)
    if count == 1 or done % 12 == 0:
        print("W", phase, f"{done}/288", count, "new", detail, "series", timer.used_bytes, flush=True)


def train(timer, context, *, resume=False, limit=None, replay=None, hook=None):
    folder, cfg, data, meta, _ = context
    if replay and replay not in meta["jobs"]:
        raise ValueError("unknown W batch")
    if not replay and not resume and any((folder/k).exists() for k in ("batches", "receipts")):
        raise ValueError("continue W with --resume")
    locked = any((folder/k).exists() for k in ("lock.json", "sealed", "scores.json"))
    complete = new = 0
    previous = None
    for group in groups(cfg):
        key = label(group)
        if replay and replay != key:
            continue
        timer.between()
        raw, path = paths(folder, key)
        if not replay and path.exists():
            load(context, group)
            complete += 1
            continue
        if not replay and locked:
            raise ValueError("cannot regenerate a locked receipt")
        if limit is not None and new >= limit:
            break
        if group[0] != previous:
            previous = group[0]
            tasks = pools(timer.root, data, previous, "train")
        if replay:
            original, proof = load(context, group)
        begin = perf_counter()
        rows, costs = make_pair(cfg, group, tasks, timer.check, replay=bool(replay))
        if replay:
            if canonical(rows) != canonical(original):
                raise ValueError("reproduction failed")
            print("W reproduced", key, len(rows), proof["digest"], flush=True)
            return True
        payload = canonical(dict(key=key, identity=meta["identity"], students=rows))
        blob = gzip.compress(payload, compresslevel=7, mtime=0)
        store(raw, blob, timer)
        if hook is not None:
            hook(key)
        if canonical(read_json(raw)) != payload:
            raise ValueError("W data differ after write")
        seconds = perf_counter()-begin
        receipt = dict(key=key, identity=meta["identity"], bytes=len(blob), digest=fingerprint(rows),
                       steps=len(rows)*cfg["steps"], extra_steps=0, hash=hash_bytes(blob), costs=costs,
                       peak_bytes=working_set_peak(), seconds=seconds,
                       finished=datetime.now().astimezone().isoformat(timespec="seconds"))
        timer.check()
        store(path, receipt, timer)
        new += 1
        complete += 1
        progress(timer, "train", key, complete, new, f"{len(blob)} bytes {seconds:.2f}s")
    print("W training", complete, "complete", new, "new", complete-new, "reused", flush=True)
    return complete


def lock(timer, context, *, create=False):
    folder, cfg, _, meta, _ = context
    path = folder/"lock.json"
    fresh = create and not path.exists()
    if fresh and any((folder/key).exists() for key in ("sealed", "scores.json")):
        raise ValueError("missing W lock after scoring")
    files = {}
    students = draws = 0
    for group in groups(cfg):
        timer.between()
        key = label(group)
        rows, receipt = load(context, group)
        students += len(rows)
        draws += sum(sum(map(sum, r["draws"])) for r in rows)
        files[key] = hash_file(paths(folder, key)[1])
    if (students != 2880 or set(files) != set(meta["jobs"])
            or {p.stem for p in (folder/"receipts").glob("*.json")} != set(files)
            or {p.name[:-8] for p in (folder/"batches").glob("*.json.gz")} != set(files)):
        raise ValueError("wrong W lock inventory")
    result = dict(manifest=hash_file(folder/"manifest.json"), files=files, students=students,
                  steps=students*cfg["steps"], frames=21*students, extra_steps=0, draws=draws)
    result["digest"] = fingerprint(result)
    sha = store(path, result, timer, create=fresh)
    if create:
        print("W lock", sha, students, "students", result["steps"], "steps", flush=True)
    return result, sha


def score(timer, context, *, limit=None):
    folder, cfg, data, meta, _ = context
    if not (folder/"lock.json").is_file():
        raise ValueError("commit the W training lock first")
    proof, digest = lock(timer, context)
    index = folder/"scores.json"
    known = read_json(index) if index.exists() else None
    if known is not None and (known["lock"] != digest or set(known["files"]) != set(meta["jobs"])):
        raise ValueError("W score inventory mismatch")
    files, new, previous = {}, 0, None
    for group in groups(cfg):
        timer.between()
        key = label(group)
        path = score_path(folder, key)
        if path.exists():
            read_scores(path, digest, key, cfg, group, known["files"][key] if known else None)
            files[key] = hash_file(path)
            continue
        if known is not None:
            raise ValueError("missing W result after sealing")
        if limit and new >= limit:
            break
        if group[0] != previous:
            previous = group[0]
            held = pools(timer.root, data, previous, "sealed")
        if hash_file(paths(folder, key)[1]) != proof["files"][key]:
            raise ValueError("changed training receipt")
        rows, _ = load(context, group)
        results = [evaluate(row, cfg["arms"][row["method"]]["fuel"], held, timer.check)
                   for row in rows]
        body = dict(key=key, lock=digest, results=results, digest=fingerprint(results))
        blob = gzip.compress(canonical(body), compresslevel=7, mtime=0)
        files[key] = store(path, blob, timer)
        read_scores(path, digest, key, cfg, group, files[key])
        new += 1
        progress(timer, "score", key, len(files), new, f"{len(blob)} bytes")
    if set(files) == set(meta["jobs"]):
        timer.between()
        if {p.name[:-8] for p in (folder/"sealed").glob("*.json.gz")} != set(files):
            raise ValueError("unexpected W score files")
        sha = store(index, dict(lock=digest, files=files), timer, create=known is None)
        print("W sealed", sha, len(files), "dyads", new, "new", flush=True)
    return len(files)


def records(timer, context):
    """No policy execution during reporting. Require the complete inventory."""
    folder, cfg, _, meta, _ = context
    proof = read_json(folder/"lock.json")
    digest = hash_file(folder/"lock.json")
    scores = read_json(folder/"scores.json")
    if (proof["manifest"] != hash_file(folder/"manifest.json")
            or proof["digest"] != fingerprint({k: v for k, v in proof.items() if k != "digest"})
            or scores["lock"] != digest or set(proof["files"]) != set(meta["jobs"])
            or set(scores["files"]) != set(meta["jobs"])
            or (proof["students"], proof["steps"], proof["frames"], proof["extra_steps"]) !=
               (2880, 115200000, 60480, 0)):
        raise ValueError("incomplete W evidence")
    draws = 0
    for group in groups(cfg):
        timer.between()
        key = label(group)
        if hash_file(paths(folder, key)[1]) != proof["files"][key]:
            raise ValueError("changed W training receipt")
        results = read_scores(score_path(folder, key), digest, key, cfg, group, scores["files"][key])
        rows, receipt = load(context, group)
        draws += sum(sum(map(sum, r["draws"])) for r in rows)
        yield group, rows, results, receipt
    if draws != proof["draws"]:
        raise ValueError("incorrect total W draws")
