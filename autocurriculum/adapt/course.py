"""Portable, outcome-free curricula for the seven locked LH arms."""
from pathlib import Path

from ..codec import atomic, canonical, fingerprint, hash_file, read_json
from ..feedback.engine import train
from ..precision.policies import pack
from ..precision.run import groups, label, paths
from ..training import learning_digest
from .batches import audited
from .registration import load_pool
from .run import load

SCHEMA = "autocurriculum/lesson-sequence/1"
MAX_BYTES = 2_000_000


def course_path(root, name, *, writing=False):
    """Never replace a source, raw record or an unrelated file during export."""
    root = Path(root).resolve()
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or path.suffix != ".json":
        raise ValueError("use a project-relative JSON file")
    actual = (root/path).resolve()
    if not actual.is_relative_to(root) or writing and not actual.is_relative_to(root/"exports"):
        raise ValueError("store a new course under exports/")
    if writing and (actual.name.startswith(".") or actual.with_name("."+actual.name+".tmp").exists()):
        raise ValueError("choose a new course name")
    return actual


def identify(context, key):
    folder, cfg, _, meta, _ = context
    if cfg["number"] != "1042" or key not in meta["jobs"]:
        raise ValueError("expected a registered LH dyad")
    group = next(g for g in groups(cfg) if label(g) == key)
    lock = read_json(folder/"lock.json")
    if (lock["digest"] != fingerprint({k: v for k, v in lock.items() if k != "digest"})
            or lock["manifest"] != hash_file(folder/"manifest.json")
            or lock["files"][key] != hash_file(paths(folder, key)[1])):
        raise ValueError("unverified training lock")
    rows, _ = load(context, group)
    return group, {(row["method"], row["seed"]): row for row in rows}


def binding(context, group, row):
    folder, cfg, data, meta, _ = context
    return dict(schema=SCHEMA, run=cfg["number"], identity=meta["identity"], lock=hash_file(folder/"lock.json"),
                batch=label(group), split=group[0], seed=row["seed"], method=row["method"],
                train_pool=data["splits"][group[0]]["files"]["train"], steps=cfg["steps"],
                learning=row["learning"], tape=row["tape"], q=row["q"])


def offsets(records):
    spent = 0
    for _, _, actions, _ in records:
        yield spent
        spent += len(actions)
    if spent != 40000:
        raise ValueError("wrong replay charge")


def validate(body, header, count):
    if (not isinstance(body, dict) or set(body) != {*header, "lessons", "starts", "digest"}
            or any(body[k] != v for k, v in header.items())
            or body["digest"] != fingerprint({k: v for k, v in body.items() if k != "digest"})):
        raise ValueError("invalid course header or digest")
    lessons, starts = body["lessons"], body["starts"]
    if (type(lessons) is not list or len(lessons) != count or fingerprint(lessons) != header["tape"]
            or any(type(item) is not list or len(item) != 2 or any(type(v) is not int for v in item)
                   for item in lessons)):
        raise ValueError("unregistered lesson sequence")
    if (type(starts) is not list or len(starts) != count or not starts or starts[0] != 0
            or not all(type(v) is int for v in starts)
            or any(not 1 <= b-a <= 24 for a, b in zip(starts, starts[1:]+[40000], strict=True))):
        raise ValueError("invalid charge positions")


def inspect(timer, context, body):
    if not isinstance(body, dict) or not isinstance(body.get("batch"), str):
        raise ValueError("missing course ID")
    group, entries = identify(context, body["batch"])
    if type(body.get("seed")) is not int or not isinstance(body.get("method"), str):
        raise ValueError("invalid student identity")
    target = body["method"], body["seed"]
    if target not in entries:
        raise ValueError("unregistered student")
    row = entries[target]
    validate(body, binding(context, group, row), row["episodes"]+int(bool(row["cut"])))
    tasks = load_pool(timer.root, context[2], group[0], "train")
    for b, i in body["lessons"]:
        if not 0 <= b < 5 or not 0 <= i < len(tasks[b]):
            raise ValueError("unknown lesson ID")
    return group, row, tasks


def reproduce(timer, context, body):
    """The training routine accepts only ordered ID pairs. No teacher, timing hints or values."""
    timer.between()
    group, row, tasks = inspect(timer, context, body)
    run, cost = train(context[1], tasks, row["method"], row["seed"], group[1],
                      timer.check, schedule=body["lessons"])
    checkpoints = run["snapshots"]
    if (cost != 0. or any(x is not None for x in run["decisions"])
            or list(offsets(run["records"])) != body["starts"]
            or fingerprint([fingerprint(s["q"]) for s in checkpoints]) != row["q"]
            or pack(checkpoints) != row["policy"] or learning_digest(run) != row["learning"]):
        raise ValueError("different histories, paid steps or Q values under the fixed course")
    print("Teacher-free replay", label(group), row["method"], row["seed"], len(body["lessons"]),
          "draws", run["steps"], "paid steps", len(checkpoints), "identical checkpoints", row["learning"],
          flush=True)
    return True


def create(timer, context, key, method, seed):
    """Regenerate assignment decisions using only training data and audited histories."""
    timer.between()
    group, entries = identify(context, key)
    if (method, seed) not in entries:
        raise ValueError("unknown course")
    _, cfg, data = context[:3]
    tasks = load_pool(timer.root, data, group[0], "train")

    def rebuild(arm, member, donor=None):
        timer.between()
        history, _ = train(cfg, tasks, arm, member, group[1], timer.check, tape=donor)
        partner = group[2] if member == group[1] else group[1]
        detail, actions = audited(cfg, (group[0], member, arm, group[1], partner),
                                  tasks, history, donor, timer.check)
        if canonical(detail) != canonical(entries[arm, member]):
            raise ValueError("cannot reproduce the enrolled course")
        return actions, list(offsets(history["records"]))

    source = None
    spec = cfg["arms"][method]
    if spec["mode"] == "yoked":
        other = group[2] if seed == group[1] else group[1]
        source, _ = rebuild(spec["donor"], other)
    lessons, starts = rebuild(method, seed, source)
    body = dict(binding(context, group, entries[method, seed]), lessons=lessons, starts=starts)
    body["digest"] = fingerprint(body)
    reproduce(timer, context, body)
    return body


def run(timer, context, args):
    write = args.phase == "export"
    path = course_path(timer.root, args.file or "exports/adapt.json", writing=write)
    if write:
        key = args.batch or context[3]["jobs"][0]
        group, _ = identify(context, key)
        body = create(timer, context, key, args.method or "live", group[2 if args.member == "B" else 1])
        payload = canonical(body)+b"\n"
        timer.between()
        if len(payload) > MAX_BYTES:
            raise ValueError("unexpected course size")
        if path.exists():
            if path.stat().st_size != len(payload) or path.read_bytes() != payload:
                raise ValueError("another file already exists at this location")
        else:
            atomic(path, payload)
        print("Course", path.relative_to(timer.root).as_posix(), hash_file(path), flush=True)
        return body
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("expected a small exported course")
    return reproduce(timer, context, read_json(path))
