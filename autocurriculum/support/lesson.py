"""Extract a few real, prospectively chosen teaching events from the first live member."""
import gzip
from pathlib import Path

from ..adapt.audit_duration import Reviewer
from ..adapt.batches import audited
from ..codec import canonical, hash_file, read_json
from ..feedback.engine import train
from ..feedback.files import store
from ..precision.run import groups, label
from .design import verify
from .records import proof
from .registry import pools
from .workflow import envelope, load, locked


def reduced(teacher, b, entry):
    """Price that menu item if the shorter-success multiplier were one."""
    i, cost, cue = entry
    key = teacher.by_origin[b].get(i)
    if key is None:
        return -1
    return teacher.coasts[key]*(1 if teacher.priority(key) else teacher.spec["gain"])


def describe(teacher, seen, b, entry):
    i, cost, cue = entry
    key = teacher.by_origin[b].get(i)
    if key is None:
        return dict(index=i, known=False, cost=cost, cue=cue, base=cost)
    records = teacher.timings.get(key, {})
    q = teacher.fits[key]
    best = q.index(max(q))
    return dict(index=i, known=True, origin=seen[b, i], bin=key[2], coasts=teacher.coasts[key],
                q=list(q), shortest=[records.get(j) for j in range(len(q))], best=best,
                cost=cost, cue=cue, base=cost if teacher.early else reduced(teacher, b, entry))


class Observer:
    """Rebuild each menu before appending the selected flight to the observer's history."""

    def __init__(self, cfg, job, sizes):
        self.teacher = Reviewer(cfg, job, sizes, None)
        self.seen = {}
        self.examples = {}
        self.replaced = 0
        self.decisions = 0
        self.draws = 0

    def __call__(self, decision, origin, text, explored, result):
        t, b, index, kind, _, info = decision
        audit = self.teacher
        audit.draw(t, b, index, self.draws)
        if audit.snapshot != decision:
            raise ValueError("different teaching evidence")
        self.draws += 1
        options = audit.most_recent
        stage = None
        alternate = index
        if options and not audit.early:
            self.decisions += 1
            alternate = min(options, key=lambda item: reduced(audit, b, item))[0]
            self.replaced += alternate != index
        if result:
            if audit.early and options and info[-1][1] == -2:
                stage = "link"
            elif not audit.early and kind == "duration" and index != alternate:
                stage = "disagreement"
            elif not audit.early and kind == "fresh":
                stage = "uniform"
            elif not audit.early and kind in ("residual", "coast"):
                stage = "coverage"
        if stage and stage not in self.examples:
            menu = [describe(audit, self.seen, b, item) for item in options or []]
            self.examples[stage] = dict(t=t, b=b, index=index, reason=kind, proposed=info[1],
                                        gate=info[2], threshold=info[3], alternate=alternate,
                                        menu=menu, origin=origin, actions=text, outcome=result,
                                        explored=explored, number=self.draws)
        if result:
            self.seen[b, index] = origin
            h, v, f = origin
            for digit in text:
                a = int(digit)
                audit.visited.append(((h, v, audit.key(h, v, f)), a, f))
                v, f = v+a-1, f-a
                h += v
            audit.finish(b, index, result == "soft")


def extract(timer, ctx, method):
    timer.between()
    cfg = ctx.cfg
    key = next(iter(groups(cfg)))
    name, seed, partner = key
    tasks = pools(timer.root, ctx.data, name, "train")
    job = name, seed, method, seed, partner
    collector = Observer(cfg, job, list(map(len, tasks)))
    raw, _ = train(cfg, tasks, method, seed, seed, timer.check, watch=collector)
    details, _ = audited(cfg, job, tasks, raw, None, timer.check)
    rows, _, _ = load(ctx, key, locked(ctx)["files"][label(key)])
    row, = (r for r in rows if (r["seed"], r["method"]) == (seed, method))
    if proof(details) != row["digest"] or collector.draws != sum(row["reasons"].values()):
        raise ValueError("independent evidence differs from enrolled practice")
    return dict(method=method, seed=seed, digest=row["digest"], split=name, draws=collector.draws,
                late_menus=collector.decisions, choices_changed=collector.replaced, examples=collector.examples)


def read_lessons(ctx):
    data = verify(read_json(ctx.folder/"lessons.json.gz"))
    if data["lock"] != hash_file(ctx.folder/"lock.json") or data["number"] != ctx.cfg["number"]:
        raise ValueError("lesson explanations belong to another lock")
    group = next(iter(groups(ctx.cfg)))
    rows, _, _ = load(ctx, group, locked(ctx)["files"][label(group)])
    if set(data["arms"]) != {"live", "joint"}:
        raise ValueError("missing personal teaching examples")
    for method, record in data["arms"].items():
        row, = (r for r in rows if (r["seed"], r["method"]) == (group[1], method))
        if (record["digest"] != row["digest"] or record["split"] != group[0]
                or record["seed"] != group[1] or record["method"] != method):
            raise ValueError("recorded teaching example does not match training")
    return data


def explain(timer, ctx):
    """Development is read-only. Confirmation extraction must precede scoring."""
    if "live" not in ctx.cfg["arms"] or ctx.cfg["arms"]["live"]["rule"]["kind"] != "duration":
        raise ValueError("requires an enrolled duration teacher")
    path = ctx.folder/"lessons.json.gz"
    if ctx.sealed and not path.exists() and any((ctx.folder/k).exists() for k in ("sealed", "scores.json")):
        raise ValueError("cannot create missing lesson records after scoring")
    locked(ctx)
    examples = {}
    for method in ("live", "joint") if ctx.sealed else ("live",):
        examples[method] = item = extract(timer, ctx, method)
        print("Verified", method, item["split"], item["seed"], item["choices_changed"],
              "choices affected out of", item["late_menus"], "late menus", list(item["examples"]), flush=True)
    data = envelope(dict(number=ctx.cfg["number"], source=hash_file(Path(__file__)),
                         lock=hash_file(ctx.folder/"lock.json"), arms=examples))
    if ctx.sealed:
        timer.between()
        if not path.exists():
            store(path, gzip.compress(canonical(data), compresslevel=8, mtime=0), timer)
        if canonical(read_lessons(ctx)) != canonical(data):
            raise ValueError("teaching trace differs")
    return data
