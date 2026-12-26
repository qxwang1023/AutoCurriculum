"""Counterbalanced timing of two implementations of the same 1127 rule."""
from datetime import datetime
from math import fsum, isfinite
from statistics import fmean, median
import sys
from time import perf_counter

from ..adapt.batches import audited
from ..adapt.resources import RAW_LIMIT, tree_size
from ..codec import canonical, fingerprint, hash_file, read_json
from ..feedback.engine import train
from ..feedback.files import store
from ..feedback.rule_duration import Rule as Duration
from ..feedback.rule_shortest import Rule as Shortest
from ..precision.run import groups, label
from ..runtime import Pause, checkpoint, working_set_peak
from .design import prepare as registered_run, verify
from .records import proof
from .registry import pools
from .workflow import envelope, load, locked


KINDS = {"duration": Duration, "shortest": Shortest}
SPEED = "configs/support-speed.json"
PATHS = [SPEED, "docs/support-cost-protocol.md", "autocurriculum/support/speed.py",
         "tools/support_speed.py", "autocurriculum/feedback/rule_shortest.py",
         "runs/1142/lock.json", "runs/1142/manifest.json", "configs/support/1127.json"]


def roster(cfg, plan):
    abba = ["duration", "shortest", "shortest", "duration"]
    baab = ["shortest", "duration", "duration", "shortest"]
    if (plan != dict(schema=1, run="1144", reference="1142", teacher="1127", pilot="1127",
                     student_index=0, methods=["live", "joint"], partitions=36,
                     orders=[abba, baab], need_faster=32, median_teacher_saving=.20,
                     median_training_saving=.05, cap=145000)
            or cfg["panel"] != "SH" or len(cfg["splits"]) != 36):
        raise ValueError("invalid 1127 timing plan")
    jobs = {}
    for i, (name, seeds) in enumerate(cfg["splits"].items()):
        if name != f"SH{i+1:02d}" or len(seeds) != 20:
            raise ValueError("incomplete timing roster")
        for j, m in enumerate(plan["methods"]):
            arm = cfg["arms"][m]
            if arm["rule"]["kind"] != "duration" or arm["rule"]["fuel"] != arm["fuel"]:
                raise ValueError("the measured teacher must use the enrolled representation")
            jobs[name+"-"+m] = dict(group=[name, *seeds[:2]], method=m, order=plan["orders"][(i+j) % 2])
    return jobs


def reserve(timer, folder, plan):
    used = tree_size(folder, timer.check) if folder.is_dir() else 0
    if used > plan["cap"] or timer.used_bytes+plan["cap"]-used >= RAW_LIMIT:
        raise Pause("insufficient space for the full timing check")
    return used


def prepare(timer, *, create=False):
    timer.between()
    plan = read_json(timer.root/SPEED)
    ctx = registered_run(timer, "1142")
    lock = locked(ctx)
    folder = timer.root/"runs/1144"
    path = folder/"manifest.json"
    fresh = create and not path.is_file()
    if (folder.is_symlink() or path.is_symlink() or (folder/"checks").is_symlink()
            or fresh and any((folder/s).exists() for s in ("checks", "summary.json"))):
        raise ValueError("invalid timing directory")
    observed = read_json(timer.root/"configs/support/1127.json")["rule"]
    jobs = roster(ctx.cfg, plan)
    for m in plan["methods"]:
        rule = ctx.cfg["arms"][m]["rule"]
        if {k: v for k, v in rule.items() if k != "fuel"} != observed:
            raise ValueError("reference teacher changed")
    manifest = envelope(dict(plan=plan, jobs=jobs, inputs={k: hash_file(timer.root/k) for k in PATHS}))
    if fresh:
        reserve(timer, folder, plan)
    store(path, manifest, timer, create=fresh)
    if create:
        print("Bound 1144", len(jobs), "units", manifest["digest"], flush=True)
    return folder, ctx, lock, manifest


def reference(ctx, group, lock, method):
    records, _, _ = load(ctx, group, lock["files"][label(group)])
    row, = (r for r in records if r["seed"] == group[1] and r["method"] == method)
    return row


def measure(timer, ctx, spec, student):
    name, first, second = spec["group"]
    m = spec["method"]
    cfg = ctx.cfg
    lessons = pools(timer.root, ctx.data, name, "train")
    arm = cfg["arms"][m]
    sizes = list(map(len, lessons))
    variants = {}
    for kind, rule in KINDS.items():
        settings = dict(arm["rule"], kind=kind)
        rule(sizes, settings)
        variants[kind] = dict(cfg, arms={**cfg["arms"], m: dict(arm, rule=settings)})
    truth = expected = actions = None
    samples = []
    for kind in spec["order"]:
        timer.check()
        observed = []

        def watch(decision, origin, text, explored, outcome):
            observed.append([decision, explored])

        begin = perf_counter()
        data, teacher = train(variants[kind], lessons, m, first, first, timer.check, watch=watch)
        elapsed = perf_counter()-begin
        samples.append([kind, teacher, elapsed])
        recorded = canonical([data, observed])
        if truth is None:
            truth, actions, expected = data, observed, recorded
        elif recorded != expected:
            raise ValueError("the strategy, teaching decision, or student differs")
        del data, observed, recorded
    audited_row, _ = audited(cfg, (name, first, m, first, second), lessons, truth, None, timer.check)
    if proof(audited_row) != student["digest"] or len(actions) != len(truth["records"]):
        raise ValueError("different from the registered training record")
    return dict(sha=student["digest"], history=fingerprint(truth), choices=fingerprint(actions),
                draws=len(actions), samples=samples)


def pilot(timer):
    ctx = registered_run(timer, "1127")
    group = next(iter(groups(ctx.cfg)))
    spec = dict(group=group, method="live", order=list(KINDS))
    row = reference(ctx, group, locked(ctx), "live")
    record = measure(timer, ctx, spec, row)
    print("SD pilot decisions identical", record["draws"], record["choices"], flush=True)


def verified(record, name, manifest, row):
    verify(record)
    samples = record["samples"]
    if (record["name"] != name or record["identity"] != manifest["digest"]
            or record["sha"] != row["digest"] or record["draws"] != sum(map(sum, row["draws"]))
            or [r[0] for r in samples] != manifest["jobs"][name]["order"]
            or any(not isfinite(s) or not 0 < t <= s for k, t, s in samples)
            or not sum(r[2] for r in samples) <= record["seconds"] < 165
            or record["peak"] is not None and not 0 < record["peak"] < 1000000000
            or any(len(record[key]) != 64 for key in ("history", "choices"))):
        raise ValueError("invalid timing unit "+name)
    return record


def contrast(rows, column):
    before, after = [[fmean(s[column] for s in row["samples"] if s[0] == k)
                      for row in rows] for k in KINDS]
    savings = [1-b/a for a, b in zip(before, after, strict=True)]
    return dict(reference_s=median(before), specialized_s=median(after),
                faster=sum(i > 0 for i in savings), median_saving=median(savings),
                total_saving=1-fsum(after)/fsum(before))


def analyze(manifest, records, files):
    jobs = manifest["jobs"]
    if set(files) != set(jobs) or set(jobs) != set(records):
        raise ValueError("timing results incomplete")
    plan = manifest["plan"]
    metrics = {}
    passed = True
    for method in plan["methods"]:
        rows = [records[name] for name in jobs if jobs[name]["method"] == method]
        if len(rows) != plan["partitions"]:
            raise ValueError("incorrect number of timing pairs")
        teacher = contrast(rows, 1)
        total = contrast(rows, 2)
        passing = (teacher["faster"] >= plan["need_faster"]
                   and teacher["median_saving"] >= plan["median_teacher_saving"]
                   and total["median_saving"] >= plan["median_training_saving"])
        passed &= passing
        metrics[method] = dict(n=len(rows), draws=sum(r["draws"] for r in rows),
                               teacher=teacher, training=total, passed=passing)
    return envelope(dict(files=files, identity=manifest["digest"], metrics=metrics, optional=passed,
                         longest=max(v["seconds"] for v in records.values()),
                         peak=max(v["peak"] or 0 for v in records.values()),
                         units=len(jobs), replays=sum(len(job["order"]) for job in jobs.values())))

def execute(timer, *, check=False, resume=False, limit=None):
    folder, ctx, lock, manifest = prepare(timer)
    path = folder/"summary.json"
    sealed = path.is_file()
    base = folder/"checks"
    if base.is_dir() and not (resume or check):
        raise ValueError("continue with --resume")
    if not sealed and check:
        raise ValueError("no complete timing summary")
    plan = manifest["plan"]
    if not sealed:
        reserve(timer, folder, plan)
    records, files = {}, {}
    completed = 0
    for name, job in manifest["jobs"].items():
        timer.between()
        row = reference(ctx, tuple(job["group"]), lock, job["method"])
        dst = base/(name+".json")
        if dst.is_file():
            answer = verified(read_json(dst), name, manifest, row)
        elif sealed or check:
            raise ValueError("missing sealed timing "+name)
        else:
            if limit is not None and completed >= limit:
                return None
            start = perf_counter()
            data = measure(timer, ctx, job, row)
            data.update(name=name, identity=manifest["digest"], peak=working_set_peak(),
                        seconds=perf_counter()-start, python=sys.version.split()[0],
                        finished=datetime.now().astimezone().isoformat(timespec="seconds"))
            answer = verified(envelope(data), name, manifest, row)
            if reserve(timer, folder, plan)+len(canonical(answer))+1 > plan["cap"]:
                raise Pause("timing records exceed their allowance")
            store(dst, answer, timer)
            completed += 1
            checkpoint(timer.root, "python tools/support_speed.py run --resume --minutes 15",
                       "1144", name, len(files)+1, len(manifest["jobs"]))
            if completed % 12 == 1:
                print(name, len(files)+1, "verified", answer["draws"], flush=True)
        files[name], records[name] = hash_file(dst), answer
    timer.between()
    if {p.stem for p in base.glob("*.json")} != set(files):
        raise ValueError("unknown timing file")
    result = analyze(manifest, records, files)
    if not sealed and reserve(timer, folder, plan)+len(canonical(result))+1 > plan["cap"]:
        raise Pause("summary exceeds the timing allowance")
    store(path, result, timer, create=not sealed)
    print("Verified", len(files), "units", completed, "new", result["metrics"],
          "optional", result["optional"], "peak", result["peak"], flush=True)
    return result
