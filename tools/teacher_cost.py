"""Check saved 031 decisions and time only the development teacher loop."""
import os

for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from datetime import datetime
import json
from pathlib import Path
from statistics import median, quantiles
import sys
from time import monotonic, perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.coach import Cached, Reference, compare, history, roster
from autocurriculum.codec import ROOT, canonical, fingerprint, read_json, write_json
from autocurriculum.multi.design import file_hash
from autocurriculum.runtime import Budget, Pause, checkpoint, exclusive, working_set_peak
from autocurriculum.teachers import choose
from autocurriculum.training import stream

FOLDER = ROOT / "runs/043"


def timed(policy, raw, pool, recipe):
    """Use the same feedback loop and checks for both implementations."""
    start = perf_counter_ns()
    teacher = policy(list(map(len, pool)), recipe)
    rng, revisit = stream(raw["seed"], "teacher"), stream(raw["seed"], "revisit")
    budget, ticks = raw["steps"], 0
    for b, ix, text, outcome in raw["records"]:
        probs, _, _ = teacher.plan(ticks, budget)
        if len(probs) != 5 or not abs(sum(probs) - 1) < 1e-10 or min(probs) < 0:
            raise ValueError("invalid distribution")
        if choose(probs, rng) != b or teacher.revisit(b, revisit) is not None:
            raise ValueError("unexpected timed draw")
        ticks += len(text)
        if outcome:
            teacher.record_lesson(b, ix, pool[b][ix], text, outcome == "soft")
    elapsed = perf_counter_ns() - start
    if ticks != budget or elapsed <= 0:
        raise ValueError("invalid timed pass")
    return elapsed


def measure(index, raw, pool, recipe, settings, guard):
    pairs = []
    for j in range(-settings["warmup_pairs"], settings["measured_pairs"]):
        order = (Reference, Cached) if (index + j) % 2 == 0 else (Cached, Reference)
        times = {}
        for policy in order:
            guard()
            times[policy] = timed(policy, raw, pool, recipe)
        if j >= 0:
            pairs.append([times[Reference], times[Cached]])
    return pairs


def summary(results, timing):
    histories = [r["pairs_ns"] for r in results if r["pairs_ns"]]
    reductions = [1 - median(b/a for a, b in pairs) for pairs in histories]
    if len(histories) != 24:
        raise ValueError("incomplete timing sample")
    q1, mid, q3 = quantiles(reductions, n=4, method="inclusive")
    positive = sum(x > 0 for x in reductions)
    before, after = [median(median(pair[k] for pair in pairs) for pairs in histories) / 1e6
                     for k in (0, 1)]
    totals = {k: sum(r["counts"][k] for r in results) for k in results[0]["counts"]}
    return dict(histories=len(results), timed=len(histories), totals=totals, extra_steps=0,
                original_ms=before, cached_ms=after, positive=positive,
                reduction=dict(min=min(reductions), q1=q1, median=mid, q3=q3, max=max(reductions)),
                passed=mid >= timing["min_median_reduction"] and positive >= timing["min_faster_histories"])


def registration(plan, timer):
    sources, entries = {}, []
    for number, method, count in plan["sources"]:
        timer.between()
        source = roster(number)
        keys = source[-1]
        if len(keys) != count or not all(k.endswith("-" + method) for k in keys):
            raise ValueError("teacher roster mismatch")
        sources[number] = source
        entries.extend((number, k) for k in keys)
    if len(entries) != 256 or len(set(k for _, k in entries)) != len(entries):
        raise ValueError("different 031 population")
    paths = ["tools/teacher_cost.py", "autocurriculum/coach.py", "docs/teacher-cost-plan.md",
             "autocurriculum/multi/policy_cached.py", "autocurriculum/multi/policy_clock.py",
             "autocurriculum/multi/policy_balance.py", "autocurriculum/teachers.py",
             "autocurriculum/training.py", "autocurriculum/multi/runner.py",
             "autocurriculum/multi/storage.py"]
    identity = dict(plan=plan, roster=[k for _, k in entries],
                    inputs={n: s[1]["identity"] for n, s in sources.items()},
                    files={p: file_hash(ROOT/p) for p in paths})
    return sources, entries, identity


def save(path, data, timer):
    timer.reserve(len(canonical(data)) + 1)
    timer.check()
    if path.exists():
        raise ValueError("existing benchmark data cannot be replaced")
    write_json(path, data)


def validate(item, expected, pair_count):
    if item["source"] != expected or item["digest"] != fingerprint(item["result"]):
        raise ValueError("different teacher check or damaged data")
    result = item["result"]
    pairs = result["pairs_ns"]
    if len(pairs) != pair_count or any(len(x) != 2 or any(type(t) is not int or t <= 0 for t in x) for x in pairs):
        raise ValueError("missing or invalid paired timings")
    return result


def check(args, start):
    timer = Budget(args.minutes, start=start, allow_acceptance=not args.measure)
    timer.between()
    plan = read_json(ROOT / "configs/teacher-cost.json")
    timing = plan["timing"]
    sources, entries, spec = registration(plan, timer)
    runtime = [sys.implementation.name, sys.version.split()[0], sys.platform]
    path = FOLDER / "config.json"
    final = FOLDER / "summary.json"
    if args.measure and not path.exists():
        save(path, dict(spec=spec, runtime=runtime), timer)
    frozen = read_json(path)
    if frozen["spec"] != spec:
        raise ValueError("benchmark identity changed")
    if args.measure and runtime != frozen["runtime"] and not final.exists():
        raise ValueError("resume with the same runtime")
    if args.measure and not args.resume and ((FOLDER / "checks").exists() or final.exists()):
        raise ValueError("use --resume to keep the committed measurements")
    identity = fingerprint(frozen)
    results, fresh, new = [], [], 0
    command = f"python tools/teacher_cost.py --minutes {args.minutes:g} --measure --resume"
    for i, (number, key) in enumerate(entries):
        timer.between()
        began = monotonic()
        raw, pool, recipe, sha = history(sources[number], key)
        expected = dict(identity=identity, key=key, source_run=number, training=sha)
        dest = FOLDER / "checks" / (key + ".json")
        timed_run = number == timing["run"]
        if args.measure and not dest.exists() and not final.exists():
            counts, _ = compare(raw, pool, recipe, timer.check)
            pairs = measure(i, raw, pool, recipe, timing, timer.check) if timed_run else []
            result = dict(counts=counts, pairs_ns=pairs)
            item = dict(source=expected, result=result, digest=fingerprint(result),
                        peak_bytes=working_set_peak(), seconds=monotonic()-began,
                        finished=datetime.now().astimezone().isoformat(timespec="seconds"))
            save(dest, item, timer)
            checkpoint(ROOT, command, "043", key, i+1, len(entries))
            new += 1
        result = validate(read_json(dest), expected, timing["measured_pairs"] if timed_run else 0)
        if not (args.measure or args.summary):
            counts, _ = compare(raw, pool, recipe, timer.check)
            if counts != result["counts"]:
                raise ValueError("replay failed for " + key)
            if args.repeat and timed_run:
                fresh.append(dict(counts=counts, pairs_ns=measure(i, raw, pool, recipe, timing, timer.check)))
        results.append(result)
        if (i + 1) in (1, 6, 12, 18, 24, 48, 112, 176, 216, 256):
            print(f"{i+1}/256 training histories checked, {new} new", flush=True)
        if args.max_batches and new >= args.max_batches and i + 1 < len(entries):
            raise Pause("batch limit")
    timer.between()
    report = dict(identity=identity, digest=fingerprint(results), **summary(results, timing))
    if args.measure and not final.exists():
        save(final, report, timer)
    if read_json(final) != report:
        raise ValueError("saved timing summary mismatch")
    print("Saved", json.dumps(report, sort_keys=True))
    if args.repeat:
        print("New timing only, not saved", json.dumps(summary(fresh, timing), sort_keys=True))
    print("Peak process memory", round((working_set_peak() or 0) / 2**20, 1), "MiB")
    if not report["passed"]:
        raise ValueError("timing target missed, keep the reference policy")


def main():
    start = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--measure", action="store_true", help="record missing 043 measurements once")
    group.add_argument("--summary", action="store_true", help="validate evidence without replanning")
    group.add_argument("--repeat", action="store_true", help="also re-time the 24 D histories without writing")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--max-batches", type=int)
    args = parser.parse_args()
    if args.max_batches is not None and (not args.measure or args.max_batches < 1):
        parser.error("--max-batches needs a positive count and --measure")
    print("Python", sys.executable, "| stored training histories, synthetic/offline | CPU threads=1", flush=True)
    try:
        with exclusive():
            check(args, start)
    except (Pause, KeyboardInterrupt) as exc:
        print("Paused.", str(exc) or "interrupted", "Repeat the command with --resume.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
