"""Versioned experiments with one committed method/seed/condition at a time."""
from datetime import datetime
from pathlib import Path
import sys
from time import perf_counter

from .codec import ROOT, fingerprint, hash_file, read_json, source_id, write_json
from .evaluation import evaluate
from .pools import build, height_shift
from .runtime import Budget, checkpoint, exclusive, working_set_peak
from .snapshots import pack, unpack
from .teachers import REGISTRY
from .training import job_id, jobs, learning_digest, train
from .world import HORIZON

SCHEMA = 1


def code_id():
    return source_id("codec", "world", "student", "training", "teachers", "pools", "evaluation", "snapshots")


def run_path(number, root=ROOT):
    if not (number.isascii() and number.isdigit() and len(number) == 3):
        raise ValueError("use a three-digit run ID")
    return Path(root) / "runs" / number


def validate(config):
    steps, stride = config["steps"], config["stride"]
    if not (isinstance(steps, int) and isinstance(stride, int) and 0 < stride <= steps <= 100000):
        raise ValueError("check stride or budget")
    if steps % stride or steps // stride > 64:
        raise ValueError("use up to 64 equally spaced intervals")
    if type(config["split_seed"]) is not int:
        raise ValueError("invalid split seed")
    goal = config["target"]
    if not (0 <= goal["rate"] <= 1 and type(goal["consecutive"]) is int and goal["consecutive"] > 0):
        raise ValueError("invalid attainment criterion")
    for k in ("seeds", "methods", "variants"):
        if not config[k] or len(config[k]) != len(set(config[k])):
            raise ValueError("empty or duplicate " + k)
    if not all(type(s) is int and s >= 0 for s in config["seeds"]):
        raise ValueError("invalid seed list")
    if not set(config["methods"]) <= set(REGISTRY):
        raise ValueError("unknown teacher")
    if not set(config["variants"]) <= {"base", "shock"}:
        raise ValueError("unknown experiment variant")
    s = config["student"]
    if s.get("encoding", "width3") not in {"width3", "legal", "partial"}:
        raise ValueError("invalid fuel encoder")
    if not (0 < s["alpha"] <= 1 and 0 <= s["gamma"] <= 1 and 0 < s["anneal_fraction"] <= 1
            and 0 <= s["epsilon_end"] <= s["epsilon_start"] <= 1):
        raise ValueError("invalid student parameters")
    t = config["teacher"]
    if type(t["window"]) is not int or type(t["warm_each"]) is not int:
        raise ValueError("window and warmup must be integers")
    if not (0 <= t["retreat"] < t["promote"] <= 1 and t["window"] >= 1 and t["warm_each"] >= 0
            and 0 <= t["uniform_mix"] <= 1 and t["smooth"] >= 0 and t["forget_weight"] >= 0
            and 0 <= t.get("preview_mix", 0.2) <= 1 and t.get("deficit_weight", 0.5) >= 0):
        raise ValueError("invalid teacher parameters")
    if "shock" in config["variants"]:
        a = config["shock"]
        if any(type(a[k]) is not int for k in ("at", "episodes", "stride", "until")):
            raise ValueError("invalid intervention clock")
        if not (0 < a["at"] and a["episodes"] > 0 and a["stride"] > 0 and a["until"] > 0
                and a["until"] % a["stride"] == 0 and a["until"] // a["stride"] <= 64
                and a["at"] + HORIZON * a["episodes"] + a["until"] < steps):
            raise ValueError("insufficient intervention budget")


def load_manifest(folder):
    meta = read_json(folder/"manifest.json")
    config = read_json(folder/"config.json")
    if meta["schema"] != SCHEMA or fingerprint(config) != meta["config"]:
        raise ValueError("configuration does not match manifest")
    if meta["identity"] != fingerprint({k: v for k, v in meta.items() if k != "identity"}):
        raise ValueError("manifest mismatch")
    return meta, config


def prepare(folder, config, resume):
    validate(config)
    if (folder / "manifest.json").exists():
        if not resume:
            raise ValueError("run exists, pass --resume or use a fresh ID")
        meta, existing = load_manifest(folder)
        if config != existing or meta["code"] != code_id():
            raise ValueError("different code or configuration, use a new run ID")
        return meta
    if folder.exists() and any((folder/d).exists() for d in ("raw", "receipts", "lock.json", "sealed")):
        raise ValueError("missing manifest on a populated run")
    pools = build(config["split_seed"])
    pools["shift"] = height_shift()
    pool_hashes = {}
    write_json(folder/"config.json", config, pretty=True)
    for name, groups in pools.items():
        pool_hashes[name] = write_json(folder/"inputs"/(name+".json"), groups)
    meta = dict(schema=SCHEMA, config=fingerprint(config), code=code_id(), pools=pool_hashes,
                counts={k: list(map(len, g)) for k, g in pools.items()},
                jobs=[job_id(*job) for job in jobs(config)])
    meta["identity"] = fingerprint(meta)
    write_json(folder/"manifest.json", meta, pretty=True)
    return meta


def load_pool(folder, meta, name):
    file = folder/"inputs"/(name + ".json")
    if hash_file(file) != meta["pools"][name]:
        raise ValueError("pool checksum failed: " + name)
    return [[tuple(s) for s in g] for g in read_json(file)]


def paths(folder, key):
    return (folder/"raw"/(key+".json.gz"), folder/"dev"/(key+".json.gz"),
            folder/"receipts"/(key+".json"))


def receipt_for(folder, meta, key, *, check_files=True):
    raw, dev, rec = paths(folder, key)
    if not rec.is_file():
        return None
    stamp = read_json(rec)
    if stamp["key"] != key or stamp["identity"] != meta["identity"] or key not in meta["jobs"]:
        raise ValueError("batch identity mismatch: " + key)
    if check_files and (not raw.is_file() or not dev.is_file() or
                        hash_file(raw) != stamp["raw"] or hash_file(dev) != stamp["dev"]):
        raise ValueError("committed batch damaged: " + key)
    return stamp


def execute(folder, meta, config, job, train_pool, dev_pool, budget, hook=None):
    key = job_id(*job)
    raw_path, dev_path, receipt = paths(folder, key)
    started = perf_counter()
    raw, cost = train(config, train_pool, *job, guard=budget.check)
    train_time = perf_counter() - started
    digest = learning_digest(raw)
    budget.check()
    if raw["steps"] != config["steps"] or sum(len(r[2]) for r in raw["records"]) != config["steps"]:
        raise AssertionError("environment budget mismatch")
    curve = evaluate(raw, dev_pool, guard=budget.check)
    budget.check()
    stored = pack(raw)
    if learning_digest(unpack(stored)) != digest:
        raise ValueError("snapshot compression changed a result")
    raw_hash = write_json(raw_path, stored)
    if hook is not None:
        hook(key)
    dev_hash = write_json(dev_path, curve)
    budget.reserve(raw_path.stat().st_size + dev_path.stat().st_size + 2048)
    budget.check()
    stamp = dict(key=key, identity=meta["identity"], raw=raw_hash, dev=dev_hash, learning=digest,
                 python=sys.version.split()[0], training_s=train_time, teacher_s=cost, probe_steps=0,
                 peak_bytes=working_set_peak(), seconds=perf_counter() - started,
                 finished=datetime.now().astimezone().isoformat(timespec="seconds"))
    # Commit marker comes last. An uncommitted pair is safe to redo.
    write_json(receipt, stamp, pretty=True)
    return stamp


def experiment(number, config, *, resume, minutes, max_batches=None, root=ROOT, start=None,
               verbose=True, hook=None):
    folder = run_path(number, root)
    timer = Budget(minutes, root, start=start)
    timer.between()
    with exclusive(root):
        meta = prepare(folder, config, resume)
        pool = load_pool(folder, meta, "train")
        dev = load_pool(folder, meta, "dev")
        n = len(meta["jobs"])
        added = done = 0
        command = f"python run.py experiment --run {number} --minutes 20 --resume"
        for job in jobs(config):
            timer.between()
            key = job_id(*job)
            if receipt_for(folder, meta, key):
                done += 1
                continue
            if (folder/"lock.json").exists():
                raise ValueError("cannot add training batches after a lock")
            if max_batches is not None and added >= max_batches:
                break
            info = execute(folder, meta, config, job, pool, dev, timer, hook)
            added += 1
            done += 1
            checkpoint(root, command, number, key, done, n)
            if verbose:
                print(f"[{number} {done}/{n}] {key} train={info['training_s']:.3f}s "
                      f"batch={info['seconds']:.3f}s peak={(info['peak_bytes'] or 0)/1048576:.1f}MiB", flush=True)
        if verbose:
            print(f"{done}/{n} complete, {added} new, {done-added} reused, run={number} id={meta['identity'][:12]}")
        return done


def export_schedule(folder, key, path):
    meta, config = load_manifest(folder)
    if key not in meta["jobs"]:
        raise ValueError("job not in manifest")
    stamp = receipt_for(folder, meta, key)
    if stamp is None:
        raise ValueError("missing job")
    raw = read_json(paths(folder, key)[0])
    lesson_list = [row[:2] for row in raw["records"]]
    write_json(path, dict(schema=SCHEMA, key=key, identity=meta["identity"], learning=stamp["learning"],
                          lessons=lesson_list, checksum=fingerprint(lesson_list)))
    return len(lesson_list)


def replay_schedule(folder, file, timer):
    meta, config = load_manifest(folder)
    data = read_json(file)
    if data["identity"] != meta["identity"] or data["checksum"] != fingerprint(data["lessons"]):
        raise ValueError("schedule does not match run")
    key = data["key"]
    if key not in meta["jobs"] or meta["code"] != code_id():
        raise ValueError("different job or training code")
    stamp = receipt_for(folder, meta, key)
    job = next(j for j in jobs(config) if job_id(*j) == key)
    timer.between()
    raw, _ = train(config, load_pool(folder, meta, "train"), *job, guard=timer.check, schedule=data["lessons"])
    if learning_digest(raw) != data["learning"] or data["learning"] != stamp["learning"]:
        raise ValueError("replay does not reproduce actions and snapshots")
    return data["learning"]
