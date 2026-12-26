"""Change only the history used to price an actual menu at a fixed paid step."""
from collections import Counter
from datetime import datetime
import sys
from time import perf_counter

from ..adapt.audit_duration import Reviewer
from ..adapt.batches import audited
from ..adapt.resources import RAW_LIMIT
from ..codec import hash_file, read_json
from ..feedback.engine import train
from ..feedback.files import store
from ..precision.run import label
from ..runtime import Pause, working_set_peak
from .design import prepare as registered_run, verify
from .lesson import read_lessons
from .records import proof
from .registry import pools
from .tables import table
from .verification import collect
from .workflow import envelope, locked


PLAN = "configs/support-history.json"
FILES = [PLAN, "docs/support-history.md", "tools/support_history.py", "autocurriculum/support/history.py",
         "autocurriculum/support/verification.py", "autocurriculum/support/lesson.py",
         "runs/1142/manifest.json", "runs/1142/lock.json", "runs/1142/lessons.json.gz"]
METRICS = ("draws", "menus", "different", "both_known", "different_unweighted", "introduced",
           "removed", "own_multiplier_changes", "b5_menus", "b5_different")
ARMS = ("live", "joint")
PHASES = ("early", "late")


def prices(history, bucket, menu, early):
    """Only the completed-log data are consulted. Never advance another student's RNG."""
    out = []
    known = history.by_origin[bucket]
    for i in menu:
        if i not in known:
            out.append([i, -1, "unseen", -1])
            continue
        row = known[i]
        coasts = history.coasts[row]
        if early:
            if row not in history.credit and any(x in history.credit for x in history.paths.get(row, ())):
                out.append([i, -2, "link", -2])
            else:
                out.append([i, coasts, "counts", coasts])
        else:
            q = history.fits[row]
            selected = q.index(max(q))
            lengths = history.timings.get(row, {})
            shorter = min(lengths.values(), default=25) < lengths.get(selected, 25)
            cue = "duration" if shorter else "residual" if selected else "coast"
            out.append([i, coasts if shorter else 4*coasts, cue, coasts])
    return out


def pick(menu, column=1):
    return min(menu, key=lambda row: row[column])[0]


def classify(own, other, g, histories, bucket):
    if [r[0] for r in own] != [r[0] for r in other] or len(own) != 24:
        raise ValueError("different menus")
    a, b = pick(own), pick(other)
    reduced = pick(own, 3)
    changed, base = a != b, reduced != pick(other, 3)
    both = changed and all(i in h.by_origin[bucket] for h in histories for i in (a, b))
    g.update(menus=1, different=int(changed), different_unweighted=int(base), both_known=int(both),
             introduced=int(changed and not base), removed=int(base and not changed),
             own_multiplier_changes=int(a != reduced), b5_menus=int(bucket == 4),
             b5_different=int(changed and bucket == 4))
    return b


def replay(timer, ctx, job, tasks, expected):
    """Bind every original decision and all exploration to the registered training history."""
    split, seed, method, shared, partner = job
    assigned = []

    def observe(decision, origin, text, explored, outcome):
        assigned.append(decision)

    course, _ = train(ctx.cfg, tasks, method, seed, shared, timer.check, watch=observe)
    row, _ = audited(ctx.cfg, job, tasks, course, None, timer.check)
    if proof(row) != expected["digest"] or len(course["records"]) != len(assigned):
        raise ValueError("different training commitment")
    return list(zip(assigned, course["records"], strict=True))


class Student:
    """Advance only the completions that have occurred before the next menu."""

    def __init__(self, cfg, job, tasks, timeline, watch):
        self.history = Reviewer(cfg, job, list(map(len, tasks)), None)
        self.tasks = tasks
        self.queue = timeline
        self.pending = None
        self.next_time = 0
        self.through = 0
        self.finished = 0
        self.index = 0
        self.watch = {v["t"]: (key, v) for key, v in watch.items() if v["menu"]}
        self.examples = {}
        self.counters = {stage: Counter({k: 0 for k in METRICS}) for stage in PHASES}

    def complete(self, paid):
        if self.next_time != paid or self.pending is None:
            return
        b, index, moves, outcome = self.pending
        self.pending = None
        if outcome:
            history = self.history
            h, v, f = self.tasks[b][index]
            for a in map(int, moves):
                history.visited.append(((h, v, history.key(h, v, f)), a, f))
                f -= a
                v += a-1
                h += v
            history.finish(b, index, outcome == "soft")
            self.through = paid
            self.finished += 1
        elif paid != 40000:
            raise ValueError("unexpected incomplete episode")

    def choose(self, paid, partner):
        if paid != self.next_time:
            return
        if self.pending is not None or partner.through > paid or self.through > paid:
            raise ValueError("invalid completion boundary")
        decision, record = self.queue[self.index]
        b, i, actions, outcome = record
        h, other = self.history, partner.history
        h.draw(paid, b, i, self.index)
        if h.snapshot != decision:
            raise ValueError("different logged decision")
        counts = self.counters["early" if paid < 8000 else "late"]
        counts["draws"] += 1
        if h.most_recent:
            menu = [k for k, cost, tag in h.most_recent]
            own = prices(h, b, menu, paid < 8000)
            peer = prices(other, b, menu, paid < 8000)
            if [r[:3] for r in own] != h.most_recent or pick(own) != i:
                raise ValueError("different menu price, cue or order")
            alternative = classify(own, peer, counts, (h, other), b)
            if paid in self.watch:
                kind, observed = self.watch[paid]
                evidence = [[r["index"], r["cost"], r["cue"], r["base"]] for r in observed["menu"]]
                if observed["index"] != i or observed["b"] != b or evidence != own:
                    raise ValueError("different preselected lesson")
                self.examples[kind] = dict(paid=paid, selected=i, alternate=alternative, menu=peer,
                                           through=partner.through, completed=partner.finished)
        elif decision[3] != "fresh":
            raise ValueError("unexplained draw without a menu")
        self.index += 1
        self.pending = record
        self.next_time = paid+len(actions)

    def evidence(self):
        if (self.index != len(self.queue) or self.pending or self.next_time != 40000
                or {k for k, _ in self.watch.values()} != set(self.examples)):
            raise ValueError("missed a lesson or a selected event")
        return dict(counts=self.counters, examples=self.examples)


def synchronous(students, guard):
    """Finish both simultaneous episodes before either new draw."""
    paid = 0
    while True:
        if not paid % 256:
            guard()
        for s in students:
            s.complete(paid)
        if paid == 40000:
            break
        students[0].choose(paid, students[1])
        students[1].choose(paid, students[0])
        nxt = min(s.next_time for s in students)
        if not paid < nxt <= 40000:
            raise ValueError("time did not advance")
        paid = nxt
    return [s.evidence() for s in students]


def produce(timer, ctx, group, registered, digest):
    start = perf_counter()
    tasks = pools(timer.root, ctx.data, group[0], "train")
    index = {(r["seed"], r["method"]): r for r in registered}
    examples = read_lessons(ctx)["arms"] if group[0] == "SH01" else {}
    result = {}
    for m in ARMS:
        students = []
        for a, b in (group[1:], group[1:][::-1]):
            job = group[0], a, m, group[1], b
            observed = replay(timer, ctx, job, tasks, index[a, m])
            watch = examples[m]["examples"] if examples and a == group[1] else {}
            students.append(Student(ctx.cfg, job, tasks, observed, watch))
        result[m] = synchronous(students, timer.check)
    return envelope(dict(key=label(group), manifest=digest, contributions=result,
                         seconds=perf_counter()-start, peak=working_set_peak(), python=sys.version.split()[0],
                         finished=datetime.now().astimezone().isoformat(timespec="seconds")))

def prepare(timer, *, create=False):
    timer.between()
    ctx = registered_run(timer, "1142")
    lock = locked(ctx)
    plan = read_json(timer.root/PLAN)
    if (plan != dict(schema=1, run="1146", training="1142", methods=list(ARMS), dyad=0,
                     partitions=36, students=144, sample=24, switch=8000, price=4, bytes=145000)
            or len(ctx.cfg["splits"]) != plan["partitions"]):
        raise ValueError("unexpected fixed-menu study")
    required = dict(kind="duration", early_candidates=24, late_candidates=24, until=8000,
                    scope="any", gain=1, extra=4, focus="next", condition="burn")
    for m in ARMS:
        rule = ctx.cfg["arms"][m]["rule"]
        if any(rule[k] != v for k, v in required.items()):
            raise ValueError("only 1127 can be repriced")
    jobs = [label((s, *seeds[:2])) for s, seeds in ctx.cfg["splits"].items()]
    folder = timer.root/"runs/1146"
    manifest = envelope(dict(plan=plan, jobs=jobs, inputs={k: hash_file(timer.root/k) for k in FILES}))
    path = folder/"manifest.json"
    fresh = create and not path.is_file()
    if (folder.is_symlink() or (folder/"parts").is_symlink() or path.is_symlink()
            or fresh and any((folder/s).exists() for s in ("parts", "summary.json"))):
        raise ValueError("unexpected history archive")
    if fresh and timer.used_bytes+plan["bytes"] >= RAW_LIMIT:
        raise Pause("insufficient space for paired histories")
    store(path, manifest, timer, create=fresh)
    if create:
        print("Bound 1146", len(jobs), "first dyads", manifest["digest"], flush=True)
    return ctx, lock, folder, manifest


def validate(record, key, identity, registered):
    verify(record)
    if (record["manifest"] != identity or record["key"] != key or not 0 < record["seconds"] < 165
            or record["peak"] is not None and not 0 < record["peak"] < 1000000000
            or set(record["contributions"]) != set(ARMS)):
        raise ValueError("changed menu diagnostic")
    for m, pair in record["contributions"].items():
        for r, x in zip([v for v in registered if v["method"] == m], pair, strict=True):
            for phase in PHASES:
                cell = x["counts"][phase]
                n = sum(v for k, v in r["reasons"].items() if k.startswith(phase+"_"))
                if (set(cell) != set(METRICS) or any(type(v) is not int or v < 0 for v in cell.values())
                        or cell["draws"] != n or cell["menus"] != n-r["reasons"].get(phase+"_fresh", 0)
                        or not cell["both_known"] <= cell["different"] <= cell["menus"]
                        or cell["introduced"] > cell["different"] or cell["removed"] > cell["different_unweighted"]
                        or cell["different"]-cell["different_unweighted"] != cell["introduced"]-cell["removed"]
                        or cell["b5_different"] > cell["b5_menus"] or cell["b5_menus"] > cell["menus"]
                        or phase == "early" and any(cell[k] for k in ("introduced", "removed", "own_multiplier_changes"))):
                    raise ValueError("invalid history totals "+key+" "+phase)
            for example in x["examples"].values():
                if (not 0 <= example["through"] <= example["paid"] or len(example["menu"]) != 24
                        or example["alternate"] != pick(example["menu"])):
                    raise ValueError("incorrect historical information boundary")


class Findings:
    def __init__(self):
        self.examples = {}
        self.totals = {m: {p: Counter() for p in PHASES} for m in ARMS}
        self.rows = []

    def add(self, split, registered, material):
        for m in ARMS:
            members = [r["seed"] for r in registered if r["method"] == m]
            for j, item in enumerate(material[m]):
                if item["examples"]:
                    if split != "SH01" or j != 0:
                        raise ValueError("unplanned teaching examples")
                    self.examples[m] = item["examples"]
                for p in PHASES:
                    data = item["counts"][p]
                    self.totals[m][p].update(data)
                    self.rows.append([split, m, members[j], members[1-j], p, *[data[k] for k in METRICS]])

    def stats(self):
        if len(self.rows) != 288 or set(self.examples) != set(ARMS):
            raise ValueError("incomplete fixed-menu diagnostic")
        return dict(totals=self.totals, examples=self.examples, students=144,
                    decisions=sum(g["draws"] for x in self.totals.values() for g in x.values()))

    def csv(self):
        return table(["split", "method", "seed", "partner", "phase", *METRICS], self.rows)


def execute(timer, *, check=False, resume=False, limit=None):
    return collect(timer, *prepare(timer), resume=resume, check=check, limit=limit, results=Findings(),
                   command="python tools/support_history.py run --resume --minutes 20",
                   produce=produce, validate=validate)


def include(timer, payloads):
    if not (timer.root/"runs/1146/summary.json").is_file():
        return None
    summary, results = execute(timer, check=True)
    payloads["support_history.csv"] = results.csv()
    return {k: v for k, v in summary.items() if k != "files"}
