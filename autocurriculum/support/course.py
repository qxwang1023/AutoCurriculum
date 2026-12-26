"""Export ordered lessons, then replay with the teacher disconnected."""
from ..adapt.batches import audited
from ..adapt.course import MAX_BYTES, course_path, offsets, validate
from ..codec import atomic, canonical, fingerprint, hash_file, read_json
from ..feedback.engine import train
from ..precision.policies import pack
from ..precision.run import groups, label
from ..training import learning_digest
from .codec import separate
from .records import proof
from .registry import pools
from .workflow import load, locked

SCHEMA = "autocurriculum/lesson-sequence/2"


def entries(ctx, key):
    if not isinstance(key, str) or key not in ctx.meta["jobs"]:
        raise ValueError("choose an enrolled batch")
    group, = (g for g in groups(ctx.cfg) if label(g) == key)
    binding = locked(ctx)
    rows, _, data = load(ctx, group, binding["files"][key])
    policies = separate(data["stream"], len(rows)) if ctx.sealed else [None]*len(rows)
    return group, {(row["method"], row["seed"]): (row, policy)
                   for row, policy in zip(rows, policies, strict=True)}


def header(ctx, group, row):
    return dict(schema=SCHEMA, run=ctx.cfg["number"], identity=ctx.meta["identity"],
                lock=hash_file(ctx.folder/"lock.json"), training=row["digest"], batch=label(group),
                split=group[0], seed=row["seed"], method=row["method"], steps=ctx.cfg["steps"],
                train_pool=ctx.data["splits"][group[0]]["files"]["train"])


def other_member(group, seed):
    if seed == group[1]:
        return group[2]
    if seed == group[2]:
        return group[1]
    raise ValueError("expected a registered dyad member")


def identify(ctx, body):
    if (not isinstance(body, dict) or type(body.get("seed")) is not int
            or not isinstance(body.get("method"), str)):
        raise ValueError("missing course identity")
    group, index = entries(ctx, body.get("batch"))
    address = body["method"], body["seed"]
    if address not in index:
        raise ValueError("unknown course")
    row, policy = index[address]
    binding = header(ctx, group, row)
    keys = ["learning", "q", "tape", "audit", "decisions"]
    if "peer" in row:
        keys.append("source")
    for key in keys:
        value = body.get(key)
        if (not isinstance(value, str) or len(value) != 64
                or any(c not in "0123456789abcdef" for c in value)):
            raise ValueError("missing certificate for " + key)
        binding[key] = value
    validate(body, binding, row["episodes"]+int(bool(row["cut"])))
    return group, row, policy


def verify_course(ctx, group, row, body, raw, teacher_time, policy):
    """Open the training commitment with this independent, teacher-free history."""
    if (teacher_time != 0.0 or any(d is not None for d in raw["decisions"])
            or raw["steps"] != 40000 or len(raw["snapshots"]) != 21
            or [r[:2] for r in raw["records"]] != body["lessons"]
            or list(offsets(raw["records"])) != body["starts"]
            or learning_digest(raw) != body["learning"]
            or fingerprint([fingerprint(s["q"]) for s in raw["snapshots"]]) != body["q"]):
        raise ValueError("different histories, training costs or estimates")
    encoded = pack(raw["snapshots"])
    if policy is not None and policy != encoded:
        raise ValueError("different stored policy")
    detailed = {k: v for k, v in row.items() if k not in ("digest", "support", "support_masks")}
    detailed["policy"] = encoded
    for key in ("learning", "q", "tape", "audit", "decisions"):
        detailed[key] = body[key]
    if "peer" in row:
        partner = other_member(group, row["seed"])
        detailed["peer"] = dict(row["peer"], donor=partner, source=body["source"],
                                common_steps=ctx.cfg["steps"]-row["peer"]["tail_steps"])
    if proof(detailed) != row["digest"]:
        raise ValueError("certificate does not open the enrolled training digest")


def reproduce(timer, ctx, body):
    timer.between()
    group, row, policy = identify(ctx, body)
    tasks = pools(timer.root, ctx.data, group[0], "train")
    # Only the ordered pairs reach the student. Offsets and certificates are checks.
    raw, cost = train(ctx.cfg, tasks, row["method"], row["seed"], group[1], timer.check,
                      schedule=body["lessons"])
    verify_course(ctx, group, row, body, raw, cost, policy)
    print("Teacher-free replay", label(group), row["method"], row["seed"], len(body["lessons"]),
          "lessons, 40000 paid steps, 21 identical checkpoints", body["learning"], flush=True)
    return True


def create(timer, ctx, key, method, member):
    timer.between()
    group, index = entries(ctx, key)
    if method not in ctx.cfg["arms"] or member not in ("A", "B"):
        raise ValueError("unexpected teacher or member")
    seed = group[1] if member == "A" else group[2]
    tasks = pools(timer.root, ctx.data, group[0], "train")

    def rebuild(name, student, tape=None):
        timer.between()
        raw, _ = train(ctx.cfg, tasks, name, student, group[1], timer.check, tape=tape)
        job = group[0], student, name, group[1], other_member(group, student)
        details, lessons = audited(ctx.cfg, job, tasks, raw, tape, timer.check)
        if proof(details) != index[name, student][0]["digest"]:
            raise ValueError("teacher decisions or student measurements differ")
        return details, lessons, list(offsets(raw["records"]))

    arm = ctx.cfg["arms"][method]
    tape = None
    if arm["mode"] == "yoked":
        _, tape, _ = rebuild(arm["donor"], other_member(group, seed))
    details, lessons, starts = rebuild(method, seed, tape)
    body = dict(header(ctx, group, index[method, seed][0]), lessons=lessons, starts=starts)
    for field in ("learning", "q", "tape", "audit", "decisions"):
        body[field] = details[field]
    if tape is not None:
        body["source"] = details["peer"]["source"]
    body["digest"] = fingerprint(body)
    reproduce(timer, ctx, body)
    return body


def process(timer, ctx, args):
    writing = args.phase == "export"
    name = args.file or "exports/support-"+ctx.cfg["number"]+".json"
    path = course_path(timer.root, name, writing=writing)
    if not path.is_relative_to(timer.root/"exports"):
        raise ValueError("use a path under exports")
    if not writing:
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            raise ValueError("choose a small, existing course")
        return reproduce(timer, ctx, read_json(path))
    method = args.method or ("live" if "live" in ctx.cfg["order"] else ctx.cfg["order"][0])
    body = create(timer, ctx, args.batch or ctx.meta["jobs"][0], method, args.member or "A")
    data = canonical(body)+b"\n"
    timer.between()
    if len(data) > MAX_BYTES:
        raise ValueError("unexpected course size")
    if path.exists():
        if not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise ValueError("refusing to replace a different file")
    else:
        atomic(path, data)
    print("Course", path.relative_to(timer.root).as_posix(), hash_file(path), flush=True)
    return body
