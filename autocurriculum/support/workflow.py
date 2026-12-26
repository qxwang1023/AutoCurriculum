"""One audited pair at a time. Training never opens the sealed role."""
from datetime import datetime
import gzip
from math import isfinite
import sys
from time import perf_counter

from ..adapt.batches import audited
from ..adapt.efficient import exploration, train as efficient_train
from ..codec import canonical, fingerprint, hash_file, read_json
from ..feedback.engine import train as reference_train
from ..feedback.files import store
from ..precision.run import groups, label, paths
from ..runtime import checkpoint, working_set_peak
from .codec import combine, separate
from .design import prepare, verify
from .evaluate import measure_policy, restore
from .records import check_support, compact, expand, inspect_pair, stress_support
from .registry import CHALLENGE, pools


def envelope(data):
    return dict(data, digest=fingerprint(data))


def progress(timer, ctx, action, key, count, new, detail):
    number = ctx.cfg["number"]
    extra = " --resume" if action in ("train", "develop") else ""
    resume = f"python run.py support {action} {number}{extra} --minutes 25"
    jobs = len(ctx.meta["jobs"])
    checkpoint(timer.root, resume, number, action+" "+key, count, jobs)
    if new == 1 or count % 12 == 0 or count == jobs:
        print(number, action, f"{count}/{jobs}", new, "new", detail,
              "series", timer.used_bytes, flush=True)


def keep_traces(ctx, group, seed):
    """The first assigned student in each sealed partition supplies early replays."""
    return ctx.sealed and seed == ctx.cfg["splits"][group[0]][0]


def _expect(cfg, group):
    return [(m, seed) for m in cfg["order"] for seed in group[1:]]


def practice(ctx, group, tasks, guard, *, reference=False, watch=None):
    """Enroll independent empty tables. Only a lesson sequence crosses between students."""
    cfg = ctx.cfg
    history, costs, evidence, tapes = [], [], [], {}
    params = cfg["student"]
    exploration(cfg["steps"], params["epsilon_start"], params["epsilon_end"], params["anneal_fraction"])
    leaders = {arm["donor"] for arm in cfg["arms"].values() if arm["mode"] == "yoked"}
    engine = reference_train if reference else efficient_train
    split, a, b = group
    for method, seed in _expect(cfg, group):
        guard()
        spec = cfg["arms"][method]
        partner = b if seed == a else a
        donor = tapes.pop((spec["donor"], partner)) if spec["mode"] == "yoked" else None
        start = perf_counter()
        raw, teacher = engine(cfg, tasks, method, seed, a, guard, tape=donor)
        elapsed = perf_counter()-start
        job = split, seed, method, a, partner
        row, sequence = audited(cfg, job, tasks, raw, donor, guard)
        if method in leaders:
            tapes[method, seed] = sequence
        costs.append([elapsed, teacher, perf_counter()-start])
        if cfg["panel"] == "SC":
            evidence.append(stress_support(raw, tasks))
        if watch is not None:
            watch(job, raw, row, donor)
        history.append(row)
        del raw
    if tapes:
        raise ValueError("unconsumed sequences")
    return history, costs, evidence


def produce(ctx, group, tasks, probes, guard, *, reference=False):
    if ctx.sealed != (probes is None):
        raise ValueError("wrong pool for training")
    rows, costs, evidence = practice(ctx, group, tasks, guard, reference=reference)
    out = dict(key=label(group), identity=ctx.meta["identity"], rows=[compact(r) for r in rows])
    if ctx.sealed:
        policies = [r["policy"] for r in rows]
        out["stream"] = combine(policies)
        if separate(out["stream"], len(policies)) != policies:
            raise ValueError("policy compression mismatch")
        if evidence:
            out["support"] = evidence
    else:
        out["dev"] = [measure_policy(r["policy"], ctx.cfg["arms"][r["method"]]["fuel"], probes, guard)
                      for r in rows]
    return out, costs


def validate(ctx, group, data):
    if data["key"] != label(group) or data["identity"] != ctx.meta["identity"]:
        raise ValueError("batch binding changed")
    if (ctx.sealed != ("stream" in data) or ctx.sealed == ("dev" in data)
            or (ctx.cfg["panel"] == "SC") != ("support" in data)):
        raise ValueError("wrong type of batch evidence")
    rows = [expand(ctx.cfg, m, seed, values)
            for (m, seed), values in zip(_expect(ctx.cfg, group), data["rows"], strict=True)]
    inspect_pair(ctx.cfg, group, rows)
    if not ctx.sealed:
        for row, item in zip(rows, data["dev"], strict=True):
            restore(item, row["method"], row["seed"], sealed=False, trace_all=False)
    if "support" in data:
        for row, support in zip(rows, data["support"], strict=True):
            row["support"] = support
            row["support_masks"] = check_support(support, ctx.cfg["arms"][row["method"]]["fuel"])
    return rows


def load(ctx, group, receipt_hash=None):
    key = label(group)
    portion, receipt = paths(ctx.folder, key)
    if receipt_hash is not None and hash_file(receipt) != receipt_hash:
        raise ValueError("changed receipt after training lock")
    mark = read_json(receipt)
    n = 2*len(ctx.cfg["order"])
    if (key not in ctx.meta["jobs"] or mark["key"] != key or mark["identity"] != ctx.meta["identity"]
            or mark["steps"] != 40000*n or mark["extra_steps"] != 0 or len(mark["costs"]) != n
            or not 0 < mark["seconds"] < 165 or mark["bytes"] != portion.stat().st_size
            or any(not 0 <= b <= a <= c or not isfinite(c) for a, b, c in mark["costs"])
            or mark["hash"] != hash_file(portion)):
        raise ValueError("invalid training receipt "+key)
    data = read_json(portion)
    return validate(ctx, group, data), mark, data


def save(ctx, group, data, costs, timer, start, hook):
    key = label(group)
    portion, receipt = paths(ctx.folder, key)
    if receipt.exists():
        raise ValueError("cannot replace a receipt")
    validate(ctx, group, data)
    content = canonical(data)
    if portion.exists():
        if canonical(read_json(portion)) != content:
            raise ValueError("interrupted batch differs from deterministic regeneration")
        sha = hash_file(portion)
    else:
        sha = store(portion, gzip.compress(content, compresslevel=8, mtime=0), timer)
    if hook is not None:
        hook(key)
    if canonical(read_json(portion)) != content:
        raise ValueError("changed batch on readback")
    stamp = dict(key=key, identity=ctx.meta["identity"], hash=sha, bytes=portion.stat().st_size,
                 steps=len(costs)*40000, extra_steps=0, costs=costs, peak_bytes=working_set_peak(),
                 python=sys.version.split()[0], finished=datetime.now().astimezone().isoformat(timespec="seconds"),
                 seconds=perf_counter()-start)
    timer.check()
    store(receipt, stamp, timer)
    return stamp


def train(timer, ctx, *, resume=False, limit=None, replay=None, hook=None):
    if replay is not None and replay not in ctx.meta["jobs"]:
        raise ValueError("batch not enrolled")
    if not replay and not resume and any((ctx.folder / k).exists() for k in ("batches", "receipts")):
        raise ValueError("use --resume to continue")
    frozen = any((ctx.folder / k).exists() for k in ("lock.json", "results.json", "scores.json", "sealed"))
    prior = None
    count = new = 0
    action = "train" if ctx.sealed else "develop"
    for group in groups(ctx.cfg):
        key = label(group)
        if replay and replay != key:
            continue
        timer.between()
        if not replay and paths(ctx.folder, key)[1].is_file():
            load(ctx, group)
            count += 1
            continue
        if not replay and frozen:
            raise ValueError("missing frozen batch "+key)
        if limit is not None and new >= limit:
            break
        if group[0] != prior:
            prior = group[0]
            tasks = pools(timer.root, ctx.data, prior, "train")
            probes = None if ctx.sealed else pools(timer.root, ctx.data, prior, "dev")
        if replay:
            _, mark, original = load(ctx, group)
        begin = perf_counter()
        data, costs = produce(ctx, group, tasks, probes, timer.check, reference=bool(replay))
        if replay:
            if canonical(data) != canonical(original):
                raise ValueError("reference and recorded histories differ")
            print("Reproduced", len(costs), "students", key, mark["hash"], flush=True)
            return True
        stamp = save(ctx, group, data, costs, timer, begin, hook)
        new += 1
        count += 1
        progress(timer, ctx, action, key, count, new, f"{stamp['bytes']} bytes, {stamp['seconds']:.2f} s")
    print(ctx.cfg["number"], action, count, "complete", new, "new", count-new, "reused", flush=True)
    return count


def lock(timer, ctx, *, create=False):
    marker = ctx.folder / "lock.json"
    fresh = create and not marker.exists()
    if fresh and any((ctx.folder / k).exists() for k in ("sealed", "scores.json", "results.json")):
        raise ValueError("cannot replace a missing lock after analysis")
    inventory = {}
    students = draws = 0
    for group in groups(ctx.cfg):
        timer.between()
        key = label(group)
        rows, _, _ = load(ctx, group)
        inventory[key] = hash_file(paths(ctx.folder, key)[1])
        students += len(rows)
        draws += sum(r["episodes"]+bool(r["cut"]) for r in rows)
    if (set(inventory) != set(ctx.meta["jobs"])
            or {p.stem for p in (ctx.folder / "receipts").glob("*.json")} != set(inventory)
            or {p.name[:-8] for p in (ctx.folder / "batches").glob("*.json.gz")} != set(inventory)):
        raise ValueError("unexpected or missing batch")
    data = envelope(dict(manifest=hash_file(ctx.folder / "manifest.json"), files=inventory, students=students,
                         steps=40000*students, extra_steps=0, snapshots=21*students, draws=draws))
    tag = store(marker, data, timer, create=fresh)
    if create:
        print("Training lock", ctx.cfg["number"], tag, students, "students", data["steps"], "steps", flush=True)
    return data, tag


def locked(ctx):
    data = verify(read_json(ctx.folder / "lock.json"))
    n = 2*len(ctx.meta["jobs"])*len(ctx.cfg["order"])
    if (data["manifest"] != hash_file(ctx.folder / "manifest.json")
            or set(data["files"]) != set(ctx.meta["jobs"])
            or (data["students"], data["steps"], data["extra_steps"], data["snapshots"]) !=
            (n, 40000*n, 0, 21*n)):
        raise ValueError("changed training lock")
    return data


def score_path(ctx, key):
    return ctx.folder / "sealed" / (key+".json.gz")


def both_locks(timer, ctx, *, inspect_all=False):
    """A missing stress lock also blocks sealed access in the ordinary study."""
    if not ctx.sealed:
        raise ValueError("development does not permit sealed access")
    result = {}
    for kind in ("confirmation", "stress"):
        number = ctx.plan[kind]
        other = ctx if ctx.cfg["number"] == number else prepare(timer, number)
        if other.cfg["binding"] != ctx.cfg["binding"]:
            raise ValueError("the same two choices must be used in both panels")
        if inspect_all:
            _, sha = lock(timer, other)
        else:
            locked(other)
            sha = hash_file(other.folder / "lock.json")
        result[number] = sha
    return result


def check_scores(ctx, locks, index):
    if (verify(index)["locks"] != locks or set(index["files"]) != set(ctx.meta["jobs"])):
        raise ValueError("changed observation index")


def read_scores(ctx, group, locks, *, expected=None):
    key = label(group)
    path = score_path(ctx, key)
    if expected is not None and hash_file(path) != expected:
        raise ValueError("observation hash mismatch "+key)
    data = verify(read_json(path))
    if data["locks"] != locks or data["key"] != key:
        raise ValueError("changed observation identity "+key)
    return [restore(item, method, seed, sealed=True, trace_all=keep_traces(ctx, group, seed))
            for item, (method, seed) in zip(data["results"], _expect(ctx.cfg, group), strict=True)]


def paired_evidence(result, row, pool):
    for start, mask in zip(CHALLENGE, row["support_masks"], strict=True):
        j = pool[4].index(list(start))
        if mask != int(result["flights"][-1][j][0]):
            raise ValueError("launch evidence differs from the saved decision")


def score(timer, ctx, *, limit=None):
    locks = both_locks(timer, ctx, inspect_all=True)
    training = locked(ctx)
    marker = ctx.folder / "scores.json"
    old = read_json(marker) if marker.is_file() else None
    if old is not None:
        check_scores(ctx, locks, old)
    files = {}
    previous = shifted = None
    new = 0
    for group in groups(ctx.cfg):
        timer.between()
        key = label(group)
        path = score_path(ctx, key)
        if path.exists():
            read_scores(ctx, group, locks, expected=old["files"][key] if old is not None else None)
            files[key] = hash_file(path)
            continue
        if old is not None:
            raise ValueError("lost registered observations "+key)
        if limit is not None and new >= limit:
            break
        if previous != group[0]:
            previous = group[0]
            pool = pools(timer.root, ctx.data, previous, "sealed")
            if shifted is None:
                shifted = pools(timer.root, ctx.data, previous, "shift")
        rows, _, data = load(ctx, group, training["files"][key])
        policies = separate(data["stream"], len(rows))
        results = []
        for policy, row in zip(policies, rows, strict=True):
            m, seed = row["method"], row["seed"]
            keep = keep_traces(ctx, group, seed)
            item = measure_policy(policy, ctx.cfg["arms"][m]["fuel"], pool,
                                  timer.check, shift=shifted, trace_all=keep)
            parsed = restore(item, m, seed, sealed=True, trace_all=keep)
            if "support" in row:
                paired_evidence(parsed, row, pool)
            results.append(item)
        blob = gzip.compress(canonical(envelope(dict(key=key, locks=locks, results=results))),
                             compresslevel=8, mtime=0)
        files[key] = store(path, blob, timer)
        read_scores(ctx, group, locks, expected=files[key])
        new += 1
        progress(timer, ctx, "score", key, len(files), new, f"{len(blob)} bytes")
    if len(files) == len(ctx.meta["jobs"]):
        timer.between()
        if {p.name[:-8] for p in (ctx.folder / "sealed").glob("*.json.gz")} != set(files):
            raise ValueError("unexpected outcome file")
        index = envelope(dict(locks=locks, files=files))
        sha = store(marker, index, timer, create=old is None)
        print(ctx.cfg["number"], "scored", training["students"], "students", sha, new, "new", flush=True)
    return len(files)
