"""Small development reports. This module cannot read confirmation scores."""
from collections import Counter

from ..codec import fingerprint
from ..multi.design import batch_key
from ..multi.runner import load_batch
from .assign import registered
from .files import store
from .metrics import balance, fuel_score, peer_match, student, summarize, teacher_score
from .plan import study, subjects
from .runner import donor_key, validate_stamp


def table_rows(number, timer):
    folder, cfg, meta, _ = study(number, timer)
    if cfg["stage"] == "confirmation":
        raise ValueError("T is unavailable for development")
    groups = {m: [] for m in cfg["order"]}
    peers = {}
    failures = {m: Counter() for m in groups}
    files, schedules = {}, {}
    for j, job in enumerate(subjects(cfg)):
        timer.between()
        key = batch_key(*job[:3])
        method = job[2]
        mode = cfg["arms"][method]["mode"]
        paired = donor_key(cfg, job)
        info, stamp = load_batch(folder, meta, key)
        records = info["raw"]["records"]
        if mode == "live":
            schedules[key] = [r[:2] for r in records]
        if paired:
            tape = schedules.pop(paired)
            peers.setdefault(method, []).append(peer_match(tape, [r[:2] for r in records]))
        validate_stamp(meta, key, stamp, cfg, paired, fingerprint(tape) if paired else None)
        files[key] = stamp["hash"]
        measurement = info["dev"]
        if not measurement:
            raise ValueError("missing development measurement")
        groups[method].append(student(cfg, job, info, stamp, measurement))
        for e in measurement["errors"]:
            failures[method][(e["kind"], e["state"][2], e["action"])] += 1
    if schedules or set(files) != set(meta["jobs"]):
        raise ValueError("unpaired or missing jobs")
    return cfg, groups, peers, failures, fingerprint(files)


def simple(rows, peers, failures):
    table, means, stats = {}, {}, {}
    for method, group in rows.items():
        table[method], means[method] = summarize(group)
        stats[method] = dict(score=float(fuel_score(group)),
                             errors=[[*k, v] for k, v in sorted(failures[method].items())])
    return table, means, stats


def save(number, timer):
    timer.between()
    registration, _, _ = registered(timer.root)
    cfg, groups, peers, failures, source = table_rows(number, timer)
    table, means, stats = simple(groups, peers, failures)
    extra = {}
    if peers:
        if cfg["stage"] == "development":
            fuel_run = cfg["binding"]["fuel_choice"]
            from ..codec import read_json
            panel = read_json(timer.root / "runs/060/choice.json")
            if fingerprint(panel) != fuel_run:
                raise ValueError("fuel choice changed")
            control = panel["winner"]["id"]
            old, rows, _, _, control_hash = table_rows(control, timer)
            if old["arms"]["clock"]["fuel"] != cfg["arms"]["live"]["fuel"]:
                raise ValueError("mismatched clock fuel")
            clock = rows["clock"]
            extra.update(control=control, control_hash=control_hash)
        else:
            clock = groups["legacy" if cfg["stage"] == "pilot" else "clock"]
        reference = summarize(clock)[0]
        for name, matches in peers.items():
            m = cfg["arms"][name]["donor"]
            value, changes = teacher_score(groups[m], groups[name], clock)
            stats[m].update(score=float(value), effects=list(map(float, changes)),
                            clock=balance(table[m], reference, registration["match"]),
                            yoked=balance(table[m], table[name], registration["match"], matches))
    result = dict(source=source, table=table, means=means, stats=stats, **extra)
    store(timer.root / "runs" / number / "development.json", result, timer)
    print("method             area        end    strict    B5       strict/tie/absent     score")
    for name in cfg["order"]:
        s, detail = table[name], stats[name]
        counts = s["counts"]
        desc = "/".join(str(counts[k]) for k in ("strict", "tie", "unvisited"))
        print(f"{name:15} {s['auc']['mean']:.6f}  {s['end']['mean']:.6f}  "
              f"{s['strict']['mean']:.6f}  {s['b5']['mean']:.6f}  {desc:18} {detail['score']:+.7f}")
        if "effects" in detail:
            print("paired area/end against peer then clock:", [round(n, 6) for n in detail["effects"]],
                  "match", detail["yoked"]["adequate"], detail["clock"]["adequate"],
                  "max clock step gap", round(detail["clock"]["step"]["max_gap"], 5))
    return result
