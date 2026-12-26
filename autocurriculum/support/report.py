"""Regenerate the local evidence explorer from complete stored observations."""
from base64 import b64encode
from fractions import Fraction
import zlib

from ..codec import atomic, canonical, hash_bytes, hash_file, read_json
from ..precision.run import paths
from .ablation import measure as ablation
from .atlas import Atlas
from .continuation import include as include_credit
from .design import prepare
from .diagnostics import Diagnostics, export as diagnostic_files
from .history import include as include_history
from .inference import analyze
from .lesson import read_lessons
from .ranking import select, shortlist
from .registry import registered
from .tables import artifacts, table
from .workflow import envelope, locked


def materials(timer):
    plan, _, data = registered(timer.root)
    choices = {}
    for kind, name in plan["validation"].items():
        folder = timer.root/"runs"/name
        if not all((folder/file).is_file() for file in ("choice.json", "shortlist.json", "results.json")):
            raise ValueError("report cannot complete an unfinished selection")
        sd = shortlist(timer, name)
        validation = select(timer, name)
        choices[kind] = dict(run=name, selected=validation["winner"], development=sd["ranking"],
                             validation=validation["ranking"], source=hash_file(folder/"choice.json"))
    return plan, data, choices


def candidates(info):
    rows = []
    for kind, results in info.items():
        for section in ("development", "validation"):
            for place, r in enumerate(results[section], 1):
                counts = r["errors"]
                row = [kind, section, place, r["id"], r["score"], float(Fraction(r["score"])),
                       r["area"], r["end"], r["firm"], r["path"],
                       *[counts[k] for k in ("strict", "tie", "unvisited")], r["burn"]]
                row.extend(r.get(f) for f in ("matched", "feedback_match", "fixed_match", "maximum_gap"))
                row.extend(r.get(control, {}).get(k) for control in ("fixed", "peer")
                           for k in ("area", "end", "worst_two"))
                rows.append(row)
    columns = ["family", "stage", "rank", "run", "exact_score", "score", "area", "end", "firm", "path",
               "strict_errors", "other_tied_errors", "unvisited_errors", "avoidable_burns",
               "matched", "matched_transfer", "matched_fixed", "step_gap_fixed"]
    columns += [f"{c}_{k}" for c in ("fixed", "peer") for k in ("area", "end", "worst_two")]
    return table(columns, rows)


def timing(timer, tags):
    details = []
    for number in sorted(tags):
        timer.between()
        ctx = prepare(timer, number)
        lock = locked(ctx)
        for batch, expected in lock["files"].items():
            timer.between()
            path = paths(ctx.folder, batch)[1]
            if hash_file(path) != expected:
                raise ValueError("changed training receipt")
            r = read_json(path)
            times = r["costs"]
            details.append([number, ctx.cfg["panel"], batch, len(times), r["steps"], r["extra_steps"],
                            r["seconds"], r["peak_bytes"], r["bytes"], sum(c[0] for c in times),
                            sum(c[1] for c in times), sum(c[2]-c[0] for c in times)])
    rollup = dict(batches=len(details), students=sum(r[3] for r in details), steps=sum(r[4] for r in details),
                  extra_steps=sum(r[5] for r in details), batch_seconds=sum(r[6] for r in details),
                  longest=max(r[6] for r in details), peak_training_bytes=max(r[7] for r in details),
                  training_seconds=sum(r[9] for r in details), teacher_seconds=sum(r[10] for r in details))
    columns = ["run", "panel", "batch", "students", "steps", "extra_steps", "batch_seconds", "peak_bytes",
               "payload_bytes", "training_seconds", "teacher_seconds", "audit_seconds"]
    return rollup, table(columns, details)


def speed_check(timer, payloads):
    """Include verified measured timings only. Never start new measurements."""
    folder = timer.root/"runs/1144"
    if not (folder/"summary.json").is_file():
        return None
    from .speed import execute
    checked = execute(timer, check=True)
    manifest = read_json(folder/"manifest.json")
    rows = []
    for key, plan in manifest["jobs"].items():
        timer.between()
        path = folder/"checks"/(key+".json")
        if hash_file(path) != checked["files"][key]:
            raise ValueError("modified timing after verification")
        unit = read_json(path)
        for i, measurement in enumerate(unit["samples"], 1):
            rows.append([plan["group"][0], plan["group"][1], plan["method"], unit["draws"],
                         i, *measurement, unit["sha"], unit["history"], unit["choices"]])
    columns = ["split", "seed", "method", "lessons", "order", "implementation", "teacher_seconds",
               "training_seconds", "student", "history", "decisions"]
    payloads["support_speed.csv"] = table(columns, rows)
    return {k: v for k, v in checked.items() if k != "files"}


def organize(timer):
    plan, data, choices = materials(timer)
    panels, captures, replay, diagnostic = {}, {}, {}, {}
    tags = {plan["baseline"], plan["confirmation"], plan["stress"], *plan["validation"].values()}
    for section in choices.values():
        tags.update(r["id"] for r in section["development"])
    for phase in ("confirmation", "stress"):
        timer.between()
        ctx = prepare(timer, plan[phase])
        block = ctx.cfg["panel"]
        print("Reading", block, len(ctx.meta["jobs"]), "checked batches", flush=True)
        collector = Atlas(timer, ctx)
        observer = Diagnostics(ctx.cfg)

        def observe(group, row, result, item):
            collector.record(group, row, result, item)
            observer.collect(group, row, result, item, collector.origins[group[0]][4])

        analysis = analyze(timer, ctx, visit=observe, verbose=False)
        analysis["diagnostics"] = observer.summary(timer, analysis)
        diagnostic[block] = observer
        atlas = collector.package(analysis)
        replay[block] = dict(roster=atlas["roster"], dictionary=atlas["dictionary"])
        analysis["analysis_digest"] = analysis.pop("digest")
        analysis.update(lessons=read_lessons(ctx), cases=atlas["cases"], deletion=atlas["deletion"], methods=ctx.cfg["order"])
        panels[block] = analysis
        captures[block] = collector
        print(block, analysis["verdict"], flush=True)
        timer.between()
    totals, times = timing(timer, tags)
    payloads = artifacts(panels, captures)
    payloads.update(diagnostic_files(diagnostic))
    payloads["support_training.csv"] = times
    payloads["support_candidates.csv"] = candidates(choices)
    factorial, payloads["support_ablation.csv"] = ablation(timer)
    history = include_history(timer, payloads)
    attribution = include_credit(timer, replay, payloads)
    speed = speed_check(timer, payloads)
    winner = choices["teacher"]["selected"]
    spec = read_json(timer.root/"configs/support"/(winner+".json"))
    assignment = dict(identity=data["identity"], protocol=data["protocol"], enrollment=plan["registration"],
                      limits=plan["match"], steps=plan["steps"], stride=plan["stride"])
    data = envelope(dict(schema=1, assignment=assignment, selection=choices, panels=panels,
                         accounting=totals, ablation=factorial, teacher=spec, attribution=attribution,
                         history=history, speed=speed, downloads=sorted(payloads)))
    payloads["support.json"] = canonical(data)+b"\n"
    return data, replay, payloads


def viewer(root, summary, replay, files):
    """Embed all replay data. No fetch, module loading, browser storage or local server."""
    web = root/"web/support"
    template = (web/"index.html").read_text(encoding="utf8")
    source = "\n".join((web/(k+".js")).read_text(encoding="utf8")
                       for k in ("data", "scene", "replay", "analysis", "contributions", "lessons", "start"))
    keep = ("number", "methods", "table", "match", "tests", "effects",
            "verdict", "cases", "deletion", "by_split", "lessons", "diagnostics")
    panels = {p: {k: d[k] for k in keep} for p, d in summary["panels"].items()}
    # file:// links can navigate away from the viewer despite the download attribute.
    # Package the exact bytes, including line endings. The readiness receipt hashes
    # the generated HTML and must remain a separate local document.
    if set(files) != {"support.json", *summary["downloads"]}:
        raise ValueError("incomplete evidence attachments")
    attachments = {key: b64encode(zlib.compress(raw, 7)).decode("ascii") for key, raw in files.items()}
    body = dict(summary, panels=panels, replay=replay, attachments=attachments)
    data = canonical(body).decode("utf8").replace("<", "\\u003c").replace("&", "\\u0026")
    for token, value in [("@@STYLE@@", (web/"base.css").read_text(encoding="utf8")),
                         ("@@SCRIPT@@", "(() => {\n"+source+"\n})();"),
                         ("@@EVIDENCE@@", data)]:
        if template.count(token) != 1:
            raise ValueError("incomplete view template")
        template = template.replace(token, value)
    return template.encode("utf8")


def publish(timer, payloads):
    dest = timer.root/"report"
    if dest.is_symlink() or dest.resolve() != dest:
        raise ValueError("linked report folder")
    ready = envelope(dict(schema=1, files={name: hash_bytes(value) for name, value in payloads.items()}))
    files = dict(payloads)
    files["support_ready.json"] = canonical(ready)+b"\n"
    for name, content in files.items():
        timer.between()
        dst = dest/name
        if dst.parent != dest or not name.startswith("support") or dst.is_symlink():
            raise ValueError("invalid output destination")
        if dst.is_file() and hash_file(dst) == hash_bytes(content):
            continue
        atomic(dst, content)
    for name, sha in ready["files"].items():
        timer.between()
        if hash_file(dest/name) != sha:
            raise ValueError("changed output " + name)
    print("Ready report/support.html", len(files), "files", ready["digest"], flush=True)
    return ready


def build(timer):
    snapshot, replay, files = organize(timer)
    timer.between()
    files["support.html"] = viewer(timer.root, snapshot, replay, files)
    return publish(timer, files)
