"""Validate 106 decisions and the registered paired timing comparison on R."""
import os
for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.bridge_cost import compare, measure, summarize
from autocurriculum.codec import ROOT, fingerprint, hash_file, read_json
from autocurriculum.feedback.files import StudyBudget, store
from autocurriculum.feedback.plan import subjects
from autocurriculum.feedback.seal import read_proof
from autocurriculum.multi.design import batch_key
from autocurriculum.multi.runner import load_batch
from autocurriculum.practice.confirm import lock
from autocurriculum.practice.plan import manifest
from autocurriculum.practice.registration import load_pool
from autocurriculum.runtime import Pause, checkpoint, exclusive, working_set_peak

ARCHIVE = ROOT / "runs/124"


def register(timer, write):
    plan = read_json(ROOT / "configs/bridge-cost.json")
    source = manifest(plan["run"], timer)
    folder, cfg, meta, _ = source
    original = lock(timer, folder, cfg, meta)
    jobs = [job for job in subjects(cfg) if job[2] == plan["method"]]
    keys = [batch_key(*job[:3]) for job in jobs]
    if (len(jobs) != plan["histories"] or len(keys) != len(set(keys)) or
            len(cfg["splits"]) != plan["partitions"] or
            any(len(group) != 8 for group in cfg["splits"].values())):
        raise ValueError("incorrect timing roster")
    paths = ("docs/bridge-cost-plan.md", "tools/bridge_cost.py", "autocurriculum/bridge_cost.py",
             "autocurriculum/feedback/rule_projected.py", "autocurriculum/feedback/rule_bridge.py",
             "autocurriculum/feedback/classroom.py", "autocurriculum/multi/runner.py",
             "autocurriculum/practice/registration.py")
    inputs = dict(plan=plan, lock=original, jobs=keys, files={p:hash_file(ROOT / p) for p in paths})
    path = ARCHIVE / "manifest.json"
    runtime = [sys.implementation.name, sys.version.split()[0], sys.platform]
    if not path.exists():
        if (ARCHIVE / "checks").exists() or (ARCHIVE / "summary.json").exists():
            raise ValueError("missing original cost identity")
        if not write:
            raise ValueError("no saved measurements")
        store(path, dict(inputs=inputs, runtime=runtime), timer)
    frozen = read_json(path)
    if inputs != frozen["inputs"]:
        raise ValueError("evidence inputs changed")
    if write and not (ARCHIVE / "summary.json").exists() and frozen["runtime"] != runtime:
        raise ValueError("resume measurements in the original runtime")
    return source, plan, jobs, fingerprint(frozen)


def validate(item, expected, proof, n):
    result = item["result"]
    if item["input"] != expected or item["digest"] != fingerprint(result):
        raise ValueError("damaged measurement or stale input")
    counts = result["counts"]
    if (len(result["pairs_ns"]) != n or counts["steps"] != proof["steps"] or
            counts["frames"] != proof["frames"] or counts["censored"] not in (0, 1) or
            {k:counts[k] for k in ("draws","changed","fresh","coast","bridge")} != proof["counts"]):
        raise ValueError("teacher events differ from independent history")
    return result


def run(args, start):
    timer = StudyBudget(args.minutes, start=start, allow_acceptance=not args.measure)
    timer.between()
    final = ARCHIVE / "summary.json"
    if args.measure and not args.resume and ((ARCHIVE / "checks").exists() or final.exists()):
        raise ValueError("use --resume to preserve the first timing sample")
    source, plan, jobs, identity = register(timer, args.measure)
    folder, cfg, meta, assignment = source
    audit = read_json(folder / "audit.json")
    results, repeat = [], []
    previous = None
    added = 0
    command = f"python tools/bridge_cost.py --minutes {args.minutes:g} --measure --resume"
    for pos, job in enumerate(jobs, start=1):
        timer.between()
        name, seed, method, shared, _ = job
        key = batch_key(name, seed, method)
        if name != previous:
            pool = load_pool(ROOT, assignment, name, "train")
            previous = name
        timed = seed == cfg["splits"][name][plan["timed_slot"]]
        index = list(cfg["splits"]).index(name)
        proof = read_proof(folder, meta, key, expected=audit["files"][key])
        path = ARCHIVE / "checks" / (key + ".json")
        expected = dict(identity=identity, key=key, proof=audit["files"][key])
        pairs = plan["measured_pairs"] if timed else 0
        create = args.measure and not path.exists() and not final.exists()
        if create or not (args.summary or args.measure):
            begin = monotonic()
            raw = load_batch(folder, meta, key)[0]["raw"]
            if raw["seed"] != seed:
                raise ValueError("wrong student")
            counts = compare(cfg, pool, shared, raw, timer.check)
            if create or args.repeat:
                history = measure(cfg, pool, shared, raw["records"], index, plan, timer.check) if timed else []
                result = dict(counts=counts, pairs_ns=history)
                if create:
                    item = dict(input=expected, result=result, digest=fingerprint(result),
                                peak_bytes=working_set_peak(), seconds=monotonic()-begin,
                                finished=datetime.now().astimezone().isoformat(timespec="seconds"))
                    validate(item, expected, proof, pairs)
                    store(path, item, timer)
                    checkpoint(ROOT, command, "124", key, pos, len(jobs))
                    added += 1
                else:
                    repeat.append(result)
        stored = validate(read_json(path), expected, proof, pairs)
        if not (args.summary or args.measure) and stored["counts"] != counts:
            raise ValueError("disagreement during replay of " + key)
        results.append(stored)
        if pos == 1 or pos % 48 == 0:
            print(f"{pos}/{len(jobs)} R training histories checked, {added} new", flush=True)
        if args.max_batches and added >= args.max_batches and pos < len(jobs):
            print("Preserved partial measurements. Continue with", command)
            return
    timer.between()
    report = dict(identity=identity, digest=fingerprint(results), **summarize(results, plan))
    store(final, report, timer, create=args.measure)
    print("Saved", json.dumps(report, sort_keys=True))
    if args.repeat:
        print("Fresh timings, unsaved", json.dumps(summarize(repeat, plan), sort_keys=True))
    print("Peak process memory", round((working_set_peak() or 0)/2**20, 2), "MiB")
    if not report["passed"]:
        print("Timing gate missed, keep the original rule.")


def main():
    start = monotonic()
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--summary", action="store_true", help="verify saved records without redoing decisions")
    g.add_argument("--repeat", action="store_true", help="also time the same histories without writing")
    g.add_argument("--measure", action="store_true", help="record missing measurements once")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--minutes", type=float, default=10)
    p.add_argument("--max-batches", type=int)
    args = p.parse_args()
    if args.max_batches is not None and (args.max_batches < 1 or not args.measure):
        p.error("--max-batches needs a positive count and --measure")
    print("Python", sys.executable, "| R training logs, synthetic/offline | CPU threads=1", flush=True)
    try:
        with exclusive():
            run(args, start)
    except (Pause, KeyboardInterrupt) as exc:
        print("Paused.", str(exc) or "interrupted")
        return 130


if __name__ == "__main__":
    sys.exit(main())
