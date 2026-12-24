"""Assemble the LH report from immutable enrollment, training and score receipts."""
from collections import Counter
from statistics import fmean

from ..codec import hash_file, read_json
from ..precision.run import paths
from .atlas import Atlas
from .confirmation import open_trial
from .course import inspect as inspect_course
from .evidence import before_tail, check_fuel, check_lesson, exact_curve, unique_pairs
from .launches import profiles
from .origins import add, describe
from .registration import load_pool
from .statistics import analyze
from .rational import collect_lh


def choices(root):
    answer = {}
    for panel, run in (("fuel", "1040"), ("teacher", "1041")):
        folder = root/"runs"/run
        rank = read_json(folder/"choice.json")
        shortlist = read_json(folder/"shortlist.json")
        if (rank["shortlist"] != hash_file(folder/"shortlist.json")
                or rank["results"] != hash_file(folder/"results.json")
                or rank["winner"] != rank["ranking"][0]["id"]):
            raise ValueError("inconsistent validation records")
        for number, expected in shortlist["results"].items():
            if hash_file(root/"runs"/number/"results.json") != expected:
                raise ValueError("discovery summary has changed")
        answer[panel] = dict(run=run, shortlist=shortlist["shortlist"], discovery=shortlist["ranking"],
                             ranking=rank["ranking"], winner=rank["winner"])
    return answer


def receipt_stats(timer, folder, meta):
    receipts = []
    scored_bytes = 0
    for j, key in enumerate(meta["jobs"]):
        if j % 32 == 0:
            timer.between()
        receipts.append(read_json(paths(folder, key)[1]))
        scored_bytes += (folder/"sealed"/(key+".json.gz")).stat().st_size
    times = [r["seconds"] for r in receipts]
    return dict(batches=len(times), max_seconds=max(times), mean_seconds=fmean(times),
                total_seconds=sum(times), peak=max(r["peak_bytes"] or 0 for r in receipts),
                training_bytes=sum(r["bytes"] for r in receipts),
                scored_bytes=scored_bytes)


def assemble(timer):
    context = open_trial(timer, "1042")
    folder, cfg, data, meta, plan = context
    recovery = check_fuel(timer, cfg)
    records = read_json(folder/"lock.json")
    hashes = {k: hash_file(folder/(k+".json")) for k in ("manifest", "lock", "scores", "lesson", "config", "course")}
    hashes.update(registration=hash_file(timer.root/"runs/1000/manifest.json"),
                  protocol=hash_file(timer.root/"docs/adapt-protocol.md"))
    atlas, regional, failures, evidence = Atlas(cfg), {}, [], {}
    cues = {k: Counter() for k in cfg["order"]}

    def visit(group, row, result, item):
        split = group[0]
        method, seed = row["method"], row["seed"]
        if split != atlas.current:
            atlas.begin(split, load_pool(timer.root, data, split, "sealed"))
            if len(atlas.packets) % 6 == 0:
                print("Reading stored observations", split, flush=True)
        add(regional.setdefault(split, {}), atlas.pool, result)
        atlas.add(row, result, item)
        item["b5_unique_rate"] = item["initial_counts"]["b5_unique_success"]/35
        item["exact_at"] = exact_curve(result["curve"])
        if item["exact_at"][-1] != item["exact"]["end"]:
            raise ValueError("integer endpoint mismatch")
        item["reasons"] = row["reasons"]
        item["hashes"] = {k: row[k] for k in ("q", "audit", "learning", "decisions", "tape")}
        evidence[split, seed, method] = row["learning"]
        cues[method].update(row["reasons"])
        for event in result["errors"]:
            origin = atlas.pool[event["b"]][event["i"]]
            failures.append(dict(split=split, method=method, seed=seed, origin=origin, **event))

    rows, peers = collect_lh(timer, context, visit)
    timer.between()
    flights = atlas.finish()
    print("Reconstructed", flights["count"], "B5 flights. Computing paired intervals.", flush=True)
    timer.between()
    analysis = analyze(cfg, plan, rows, peers, timer.check)
    timer.between()
    diagnostic, origins, omitted = describe(regional, plan, analysis, timer.check)
    timer.between()
    launches = profiles(atlas.packets, cfg["order"], timer.between, origins)
    timer.between()
    lesson = check_lesson(folder, analysis["table"], evidence)
    course = read_json(folder/"course.json")
    timer.between()
    _, _, training_pool = inspect_course(timer, context, course)
    index = lesson["number"]-1
    b, i = course["lessons"][index]
    if (course["learning"] != lesson["learning"] or course["starts"][index] != lesson["step"]
            or b+1 != lesson["bucket"] or i != lesson["selected"] or training_pool[b][i] != lesson["origin"]):
        raise ValueError("worked example is not the registered course choice")
    n = records["students"]
    if flights["count"] != n*21*35 or len(evidence) != n or n != 8064:
        raise ValueError("incomplete LH evidence")
    totals = {k: records[k] for k in ("students", "steps", "draws", "frames", "extra_steps")}
    view = dict(schema=1, config=cfg, hashes=hashes, totals=totals, costs=receipt_stats(timer, folder, meta),
                plan=plan, analysis=analysis, origins=diagnostic, flights=flights, launches=launches, fuel=recovery,
                lesson=lesson, training_pool=training_pool, cues=cues, selection=choices(timer.root),
                before_tail=before_tail(rows, peers, analysis), unique=unique_pairs(rows, Atlas.comparisons))
    return view, rows, peers, failures, origins, omitted, atlas.packets
