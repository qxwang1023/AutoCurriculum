"""Bind the LH implementation and retain the original engine as the replay path."""
from pathlib import Path
from time import perf_counter

from ..codec import fingerprint, hash_file
from ..feedback.files import store
from ..precision.run import groups, label, paths
from .batches import audited
from .design import configure, prepare, source_files
from .efficient import exploration, train
from .registration import load_pool
from .run import load, persist, progress


def open_trial(timer, number, *, create=False):
    """Only LH has the extra implementation and analysis bindings."""
    if number != "1042":
        return prepare(timer, number, create=create)
    timer.between()
    root = timer.root
    cfg, plan, data = configure(root, number)
    if cfg["panel"] != "LH" or cfg["order"] != plan["methods"]:
        raise ValueError("wrong confirmation order")
    folder = root/"runs"/number
    manifest = folder/"manifest.json"
    fresh = create and not manifest.is_file()
    if fresh and any((folder/k).exists() for k in ("batches", "receipts", "sealed", "lock.json", "scores.json")):
        raise ValueError("lost enrollment after starting LH")
    inputs = {"1000/manifest": hash_file(root/"runs/1000/manifest.json")}
    for n in plan["validation"].values():
        inputs[n+"/choice"] = hash_file(root/"runs"/n/"choice.json")
    jobs = list(map(label, groups(cfg)))
    if len(jobs) != 576 or len(set(jobs)) != 576:
        raise ValueError("missing or duplicate LH assignment")
    sources = source_files(cfg)
    sources["precision/support"] = hash_file(Path(__file__).resolve().parents[1]/"precision/support.py")
    for name in ("confirmation", "efficient", "filtering", "calibration", "coverage",
                 "origins", "validation", "lesson"):
        sources["adapt/"+name] = hash_file(Path(__file__).with_name(name+".py"))
    header = dict(config=store(folder/"config.json", cfg, timer, create=fresh),
                  jobs=jobs, inputs=inputs, sources=sources, engine="efficient", replay="feedback/engine")
    header["identity"] = fingerprint(header)
    store(manifest, header, timer, create=fresh)
    if create:
        print("Bound LH", len(jobs), "dyads", header["identity"], flush=True)
    return folder, cfg, data, header, plan


def trained_dyad(cfg, group, tasks, guard):
    """Carry only the two necessary sets of peer tapes, no other shared state."""
    label_, a, b = group
    items, costs, tapes = [], [], {}
    params = cfg["student"]
    exploration(cfg["steps"], params["epsilon_start"], params["epsilon_end"], params["anneal_fraction"])
    leaders = {arm["donor"] for arm in cfg["arms"].values() if arm["mode"] == "yoked"}
    for method in cfg["order"]:
        spec = cfg["arms"][method]
        for seed, other in ((a, b), (b, a)):
            guard()
            source = tapes.pop((spec["donor"], other)) if spec["mode"] == "yoked" else None
            begin = perf_counter()
            raw, teacher_time = train(cfg, tasks, method, seed, a, guard, tape=source)
            duration = perf_counter()-begin
            job = label_, seed, method, a, other
            item, schedule = audited(cfg, job, tasks, raw, source, guard)
            if method in leaders:
                tapes[method, seed] = schedule
            items.append(item)
            costs.append([duration, teacher_time, perf_counter()-begin])
            del raw
    if tapes:
        raise ValueError("unconsumed schedules")
    return items, costs


def run(timer, context, *, resume=False, limit=None):
    folder, cfg, data, meta, _ = context
    if meta["engine"] != "efficient" or cfg["panel"] != "LH":
        raise ValueError("unregistered execution path")
    if not resume and any((folder/k).exists() for k in ("batches", "receipts")):
        raise ValueError("continue with --resume")
    locked = any((folder/k).exists() for k in ("lock.json", "sealed", "scores.json"))
    done = new = 0
    previous = None
    for group in groups(cfg):
        timer.between()
        key = label(group)
        if paths(folder, key)[1].is_file():
            load(context, group)
            done += 1
            continue
        if locked:
            raise ValueError("missing LH receipt after lock")
        if limit is not None and new >= limit:
            break
        if group[0] != previous:
            previous = group[0]
            tasks = load_pool(timer.root, data, previous, "train")
        begin = perf_counter()
        items, costs = trained_dyad(cfg, group, tasks, timer.check)
        receipt = persist(context, group, items, costs, begin, timer, None)
        new += 1
        done += 1
        progress(timer, context, "train", key, done, new,
                 f"{receipt['bytes']} bytes {receipt['seconds']:.2f}s")
    print("LH training", done, "complete", new, "new", done-new, "reused", flush=True)
    return done
