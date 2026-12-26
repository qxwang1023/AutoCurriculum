"""Continue the same training-only attribution in a second bounded volume."""
from ..adapt.resources import RAW_LIMIT, tree_size
from ..codec import hash_file, read_json
from ..feedback.files import store
from ..precision.run import groups, label
from ..runtime import Pause
from . import credit
from .verification import collect
from .workflow import envelope, load

PLAN = "configs/support-continuation.json"
INPUTS = [PLAN, "docs/support-continuation.md", "autocurriculum/support/continuation.py",
          "tools/support_continuation.py", "runs/1145/manifest.json"]


def partition(jobs, filenames):
    """Only a nonempty contiguous prefix, in registration order, may be reused."""
    n = len(filenames)
    if not 0 < n < len(jobs) or len(set(jobs)) != len(jobs) or (
            set(filenames) != {key+".json.gz" for key in jobs[:n]}):
        raise ValueError("expected an uninterrupted prefix of the original jobs")
    return jobs[:n], jobs[n:]


def bind_prefix(timer, ctx, lock, source, original, results):
    timer.between()
    if (tree_size(source, timer.check) > original["plan"]["bytes"]
            or {p.name for p in source.iterdir()} != {"parts", "manifest.json"}):
        raise ValueError("unexpected first volume")
    base = source/"parts"
    jobs = original["jobs"]
    head, tail = partition(jobs, [p.name for p in base.iterdir()])
    ordered = list(groups(ctx.cfg))
    if [label(g) for g in ordered] != jobs:
        raise ValueError("attribution changed order")
    files = {}
    total = longest = 0.
    peak = 0
    for group, key in zip(ordered[:len(head)], head, strict=True):
        timer.between()
        path = base/(key+".json.gz")
        if not path.is_file():
            raise ValueError("missing original attribution")
        files[key] = hash_file(path)
        data = read_json(path)
        registered, _, _ = load(ctx, group, lock["files"][key])
        credit.validate(data, key, original["digest"], registered)
        results.add(group[0], registered, data["contributions"])
        total += data["seconds"]
        longest = max(longest, data["seconds"])
        peak = max(peak, data["peak"] or 0)
    return dict(files=files, seconds=total, peak=peak, longest=longest), tail


def prepare(timer, *, create=False, results=None):
    ctx, lock, source, original = credit.prepare(timer)
    plan = read_json(timer.root/PLAN)
    if plan != dict(schema=1, study="1147", parent="1145", bytes=255000, digest=original["digest"]):
        raise ValueError("unexpected continuation plan")
    if results is None:
        results = credit.Findings()
    prefix, jobs = bind_prefix(timer, ctx, lock, source, original, results)
    folder = timer.root/"runs/1147"
    file = folder/"manifest.json"
    fresh = create and not file.is_file()
    if (folder.is_symlink() or file.is_symlink() or (folder/"parts").is_symlink()
            or fresh and folder.exists() and any(folder.iterdir())):
        raise ValueError("unexpected continuation archive")
    if fresh and timer.used_bytes+plan["bytes"] >= RAW_LIMIT:
        raise Pause("not enough space for the second attribution volume")
    manifest = envelope(dict(plan=plan, prefix=prefix, jobs=jobs,
                             inputs={k: hash_file(timer.root/k) for k in INPUTS}))
    store(file, manifest, timer, create=fresh)
    if create:
        print("Bound 1147", len(prefix["files"]), "retained", len(jobs), "remaining", manifest["digest"])
    return ctx, lock, folder, manifest


def execute(timer, *, resume=False, check=False, limit=None, browser=None):
    results = credit.Findings(browser)
    context = prepare(timer, results=results)
    return collect(timer, *context, resume=resume, check=check, limit=limit, results=results,
                   command="python tools/support_continuation.py run --resume --minutes 20",
                   produce=credit.produce, validate=credit.validate)


def include(timer, replay, payloads):
    """Accept the complete original layout or the fully checked two-volume layout."""
    if not (timer.root/"runs/1147").exists():
        return credit.include(timer, replay, payloads)
    summary, rolls = execute(timer, check=True, browser=replay["SC"]["roster"])
    payloads.update(rolls.files())
    return {k: v for k, v in summary.items() if k != "files"}
