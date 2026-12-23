"""Resumable reciprocal-pair training. Only jobs with intact receipts count."""
from datetime import datetime
import sys
from time import perf_counter

from ..codec import canonical, fingerprint, hash_bytes
from ..multi.design import batch_key
from ..multi.runner import load_batch, paths, receipt
from ..multi.storage import decode, encode
from ..runtime import checkpoint, working_set_peak
from ..training import learning_digest
from .assign import pool
from .engine import train
from .files import store
from .measure import evaluate
from .plan import study, subjects


def donor_key(cfg, job):
    name, _, method, _, partner = job
    donor = cfg["arms"][method].get("donor")
    return batch_key(name, partner, donor) if donor else None


def get_tape(folder, meta, key):
    if key is None:
        return None
    info, _ = load_batch(folder, meta, key)
    return [r[:2] for r in info["raw"]["records"]]


def validate_stamp(meta, key, stamp, cfg, donor, tape_hash):
    if (stamp["identity"] != meta["identity"] or stamp["key"] != key or
            stamp["steps"] != cfg["steps"] or stamp["extra_steps"] != 0 or
            stamp["donor"] != donor or stamp["tape"] != tape_hash or
            not 0 <= stamp["teacher_s"] <= stamp["training_s"] <= stamp["seconds"]):
        raise ValueError("inconsistent student receipt " + key)


def perform(folder, cfg, meta, job, tasks, dev, timer, hook=None):
    key = batch_key(*job[:3])
    donor = donor_key(cfg, job)
    tape = get_tape(folder, meta, donor)
    name, seed, method, shared, partner = job
    start = perf_counter()
    raw, teacher = train(cfg, tasks, method, seed, shared, timer.check, tape=tape)
    training = perf_counter() - start
    digest = learning_digest(raw)
    probe = evaluate(cfg, raw, dev, timer.check) if dev is not None else None
    blob = encode(raw, probe, keep=False)
    check = decode(blob, restore=False)
    if (check["raw"]["records"] != raw["records"] or canonical(check["dev"]) != canonical(probe)
            or canonical(check["raw"]["decisions"]) != canonical(raw["decisions"])):
        raise ValueError("lossless record verification failed")
    file, marker = paths(folder, key)
    # A resumed uncommitted blob must equal the uninterrupted computation.
    store(file, blob, timer)
    if hook:
        hook(key)
    stamp = dict(key=key, identity=meta["identity"], hash=hash_bytes(blob), learning=digest,
                 decisions=fingerprint(raw["decisions"]), teacher_s=teacher, training_s=training,
                 donor=donor, tape=fingerprint(tape) if tape is not None else None,
                 draws=len(raw["records"]), steps=cfg["steps"], extra_steps=0,
                 bytes=len(blob), peak_bytes=working_set_peak(), seconds=perf_counter()-start,
                 python=sys.version.split()[0],
                 finished=datetime.now().astimezone().isoformat(timespec="seconds"))
    store(marker, stamp, timer)
    return stamp


def run(number, timer, *, resume=False, limit=None, hook=None):
    timer.between()
    folder, cfg, meta, data = study(number, timer, create=True)
    if not resume and any((folder / sub).exists() for sub in ("receipts", "batches")):
        raise ValueError("training already started, use --resume")
    if cfg["stage"] == "confirmation":
        from .seal import verify_preflight
        verify_preflight(folder, cfg, meta, timer)
    elif cfg["stage"] in ("fuel", "teacher"):
        from .select import verify_decision
        verify_decision(folder, cfg, timer)
    total = len(meta["jobs"])
    start = perf_counter()
    prev = None
    added = done = 0
    locked = any((folder / p).exists() for p in ("checks", "audit.json", "lock.json", "scores.json"))
    for job in subjects(cfg):
        timer.between()
        key = batch_key(*job[:3])
        old = receipt(folder, meta, key)
        if old is not None:
            if old["steps"] != cfg["steps"] or old["extra_steps"] or donor_key(cfg, job) != old["donor"]:
                raise ValueError("inconsistent resume record " + key)
            done += 1
            continue
        if locked:
            raise ValueError("training already frozen")
        if limit is not None and added >= limit:
            break
        if prev != job[0]:
            prev = job[0]
            tasks = pool(timer.root, data, prev, "train")
            dev = None if cfg["stage"] == "confirmation" else pool(timer.root, data, prev, "dev")
        stamp = perform(folder, cfg, meta, job, tasks, dev, timer, hook)
        added += 1
        done += 1
        checkpoint(timer.root, f"python run.py feedback train --run {number} --resume --minutes 20",
                   number, key, done, total)
        if added == 1 or done % 20 == 0 or done == total:
            print(f"[{number} {done}/{total}] {key}, {stamp['seconds']:.3f}s, "
                  f"{stamp['bytes']/1024:.1f} KiB, peak {(stamp['peak_bytes'] or 0)/2**20:.1f} MiB", flush=True)
    print(f"Training {done}/{total}, {added} new, {done-added} reused, {perf_counter()-start:.1f}s", flush=True)
    return done
