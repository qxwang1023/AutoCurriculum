"""A paired timing study of two equivalent implementations of 1023.

Imports training records only. No outcome file or evaluation pool is needed.
"""
from datetime import datetime
from math import isfinite
from statistics import mean, median
import sys
from time import perf_counter

from ..codec import canonical, fingerprint, hash_file, read_json
from ..feedback.engine import train
from ..feedback.files import store
from ..feedback.rule_preference import Rule as Specialized
from ..feedback.rule_residual import Rule as General
from ..precision.run import groups, label, paths
from ..runtime import checkpoint, working_set_peak
from .batches import audited
from .confirmation import open_trial
from .registration import load_pool
from .run import load


def paired_order(plan, partition, index):
    orders = plan["orders"]
    if orders != [["residual", "preference"], ["preference", "residual"]]:
        raise ValueError("wrong counterbalance")
    return orders[(partition+index) % 2] + orders[(partition+index+1) % 2]


def roster(cfg, plan):
    if (plan["student_index"] != 0 or plan["methods"] != ["live", "joint"]
            or plan["teacher"] != "1023" or plan["reference"] != "1042"
            or plan["number"] != "1052" or plan["trials"] != 72
            or plan["metrics"] != ["teacher_s", "training_s"]):
        raise ValueError("unregistered timing panel")
    jobs = {}
    for i, (split, seeds) in enumerate(cfg["splits"].items()):
        group = split, seeds[0], seeds[1]
        for j, method in enumerate(plan["methods"]):
            if cfg["arms"][method]["rule"]["kind"] != "residual":
                raise ValueError("wrong reference teacher")
            jobs[split+"-"+method] = dict(group=list(group), method=method,
                                          order=paired_order(plan, i, j))
    if len(jobs) != plan["trials"]:
        raise ValueError("wrong roster")
    return jobs


def prepare(timer, *, create=False):
    timer.between()
    root = timer.root
    plan = read_json(root/"configs/adapt-cost.json")
    ctx = open_trial(timer, "1042")
    source, cfg = ctx[:2]
    folder = root/"runs/1052"
    path = folder/"manifest.json"
    fresh = create and not path.exists()
    if fresh and any((folder/k).exists() for k in ("checks", "summary.json")):
        raise ValueError("unbound timings")
    lock = read_json(source/"lock.json")
    if (lock["manifest"] != hash_file(source/"manifest.json")
            or set(lock["files"]) != set(ctx[3]["jobs"])
            or lock["digest"] != fingerprint({k: v for k, v in lock.items() if k != "digest"})):
        raise ValueError("invalid LH training lock")
    rel = ("configs/adapt-cost.json", "docs/adapt-cost.md", "autocurriculum/adapt/cost.py",
           "autocurriculum/feedback/rule_preference.py", "tools/adapt_cost.py",
           "runs/1042/lock.json", "runs/1042/manifest.json")
    manifest = dict(plan=plan, jobs=roster(cfg, plan),
                    inputs={key: hash_file(root/key) for key in rel})
    manifest["identity"] = fingerprint(manifest)
    store(path, manifest, timer, create=fresh)
    if create:
        print("Bound cost", manifest["identity"], len(manifest["jobs"]), "timing units", flush=True)
    return folder, ctx, lock, manifest


def replay(timer, ctx, spec, original):
    """Keep the raw data from the first run until all four histories agree."""
    _, cfg, data, _, _ = ctx
    split, first, second = spec["group"]
    method = spec["method"]
    pool = load_pool(timer.root, data, split, "train")
    arm = cfg["arms"][method]
    sizes = list(map(len, pool))
    variants = {}
    for impl, cls in (("residual", General), ("preference", Specialized)):
        rule = dict(arm["rule"], kind=impl)
        cls(sizes, rule)  # import the modules and validate before starting either clock
        variants[impl] = dict(cfg, arms={**cfg["arms"], method: dict(arm, rule=rule)})
    timings, truth, events = [], None, None
    for implementation in spec["order"]:
        log = []

        def watch(decision, origin, text, explored, outcome):
            log.append([decision, explored])

        timer.check()
        begin = perf_counter()
        history, teacher = train(variants[implementation], pool, method, first, first,
                                 timer.check, watch=watch)
        elapsed = perf_counter() - begin
        timings.append(dict(implementation=implementation, teacher_s=teacher, training_s=elapsed))
        if truth is None:
            truth, events = history, log
        elif canonical(history) != canonical(truth) or canonical(log) != canonical(events):
            raise ValueError("changed decision, exploration, trajectory or value")
        del history, log
    row, _ = audited(cfg, (split, first, method, first, second), pool, truth, None, timer.check)
    if canonical(row) != canonical(original) or len(events) != len(truth["records"]):
        raise ValueError("timing trace differs from archived student")
    return dict(measurements=timings, student=fingerprint(original), history=fingerprint(truth),
                decisions=fingerprint(events), draws=len(events))


def pilot(timer):
    """Smoke test only. LT is independent of the timing roster."""
    ctx = open_trial(timer, "1041")
    group = next(iter(groups(ctx[1])))
    spec = dict(group=group, method="live1023", order=["residual", "preference"])
    row = reference(ctx, group, spec["method"])
    proof = replay(timer, ctx, spec, row)
    print("Equal LT histories", proof["draws"], "draws", proof["decisions"], flush=True)


def reference(ctx, group, method):
    rows, _ = load(ctx, group)
    student, = [r for r in rows if r["seed"] == group[1] and r["method"] == method]
    return student


def validate(item, key, manifest, student):
    spec = manifest["jobs"][key]
    samples = item["measurements"]
    if (item["key"] != key or item["identity"] != manifest["identity"]
            or item["student"] != fingerprint(student)
            or item["draws"] != sum(map(sum, student["draws"]))
            or any(len(item[k]) != 64 for k in ("decisions", "history"))
            or [s["implementation"] for s in samples] != spec["order"]
            or any(not 0 < s["teacher_s"] <= s["training_s"] or not isfinite(s["training_s"])
                   for s in samples)
            or not sum(s["training_s"] for s in samples) <= item["seconds"] < 165
            or item["digest"] != fingerprint({k: v for k, v in item.items() if k != "digest"})):
        raise ValueError("invalid timing record " + key)


def describe(items, metric):
    def average(row, kind):
        return mean(s[metric] for s in row["measurements"] if s["implementation"] == kind)

    before = [average(row, "residual") for row in items]
    after = [average(row, "preference") for row in items]
    savings = [1 - b/a for a, b in zip(before, after, strict=True)]
    return dict(before_median=median(before), after_median=median(after),
                before_total=sum(before), after_total=sum(after),
                faster=sum(v > 0 for v in savings), median_saving=median(savings),
                aggregate_saving=1-sum(after)/sum(before))


def summarize(manifest, observations, files):
    plan, jobs = manifest["plan"], manifest["jobs"]
    if set(observations) != set(jobs) or set(files) != set(jobs):
        raise ValueError("missing timing units")
    metrics = {}
    keep = True
    for method in plan["methods"]:
        rows = [observations[k] for k, job in jobs.items() if job["method"] == method]
        data = {k: describe(rows, k) for k in plan["metrics"]}
        metrics[method] = dict(n=len(rows), draws=sum(i["draws"] for i in rows), **data)
        keep = (keep and data["teacher_s"]["faster"] >= plan["min_faster_per_map"]
                and data["teacher_s"]["median_saving"] >= plan["min_median_teacher_reduction"]
                and data["training_s"]["median_saving"] > plan["min_median_training_reduction"])
    return dict(files=files, identity=manifest["identity"], metrics=metrics, optional=keep,
                peak_bytes=max((v["peak_bytes"] or 0 for v in observations.values()), default=0),
                units=len(jobs), replays=sum(len(spec["order"]) for spec in jobs.values()))


def execute(timer, *, check=False, resume=False, limit=None):
    folder, ctx, lock, manifest = prepare(timer)
    directory = folder/"checks"
    if directory.exists() and not (check or resume):
        raise ValueError("continue with --resume")
    index = folder/"summary.json"
    frozen = index.is_file()
    if check and not frozen:
        raise ValueError("missing timing summary")
    files, observations = {}, {}
    new = 0
    for key, spec in manifest["jobs"].items():
        timer.between()
        group = tuple(spec["group"])
        if lock["files"][label(group)] != hash_file(paths(ctx[0], label(group))[1]):
            raise ValueError("changed training receipt")
        student = reference(ctx, group, spec["method"])
        path = directory/(key+".json")
        if path.is_file():
            record = read_json(path)
            validate(record, key, manifest, student)
        elif frozen or check:
            raise ValueError("missing archived timing " + key)
        else:
            if limit is not None and new >= limit:
                return None
            begin = perf_counter()
            record = replay(timer, ctx, spec, student)
            record.update(key=key, identity=manifest["identity"], seconds=perf_counter()-begin,
                          peak_bytes=working_set_peak(), python=sys.version.split()[0],
                          finished=datetime.now().astimezone().isoformat(timespec="seconds"))
            record["digest"] = fingerprint(record)
            validate(record, key, manifest, student)
            store(path, record, timer)
            new += 1
            checkpoint(timer.root, "python tools/adapt_cost.py run --resume --minutes 15",
                       "1052", key, len(files)+1, len(manifest["jobs"]))
            if new == 1 or new % 12 == 0:
                print(key, len(files)+1, "verified", record["draws"], "draws", flush=True)
        files[key], observations[key] = hash_file(path), record
    timer.between()
    if {p.stem for p in directory.glob("*.json")} != set(files):
        raise ValueError("extra timing files")
    summary = summarize(manifest, observations, files)
    store(index, summary, timer, create=not frozen)
    print("Verified", len(files), "timings", new, "new", summary["metrics"],
          "optional", summary["optional"], flush=True)
    return summary
