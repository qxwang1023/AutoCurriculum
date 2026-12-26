"""Account for each fuel level's contribution to an observed Q value in SC.

All inputs in this module are training inputs. No evaluation is performed.
"""
from collections import Counter, defaultdict
from datetime import datetime
from math import fsum, isfinite
import sys
from time import perf_counter

from ..adapt.decoding import row_function
from ..adapt.resources import RAW_LIMIT
from ..codec import hash_file, read_json
from ..feedback.files import store
from ..precision.run import label
from ..runtime import Pause, working_set_peak
from . import approach
from .design import prepare as registered_run, verify
from .records import proof
from .registry import CHALLENGE, STRESS, pools
from .tables import table
from .verification import collect
from .workflow import envelope, locked, practice


PLAN = "configs/support-credit.json"
INPUTS = [PLAN, "docs/support-credit.md", "tools/support_credit.py", "autocurriculum/support/credit.py",
          "autocurriculum/support/approach.py",
          "runs/1143/manifest.json", "runs/1143/lock.json", "autocurriculum/support/verification.py"]
ALPHA = .18
GAMMA = .97
TOLERANCE = 2e-12
EMPTY = (0., 0., 0.)


def close(actual, expected):
    if not isfinite(actual) or not isfinite(expected) or abs(actual-expected) > TOLERANCE:
        raise ValueError("update contributions disagree with the stored estimates")


def components(events):
    """events use a paid, one-based step, reserve before acting, thrust and TD target."""
    weights = [ALPHA]*3
    grouped = defaultdict(list)
    last = 40001
    for step, fuel, action, target in reversed(events):
        if not (0 < step < last and 0 <= action <= min(fuel, 2) and 0 <= fuel <= 24
                and isfinite(target) and abs(target) <= 1.0):
            raise ValueError("invalid update history")
        last = step
        weight = weights[action]
        grouped[fuel, action].append((step, weight, weight*target))
        weights[action] *= 1-ALPHA
    return [[fuel, action, len(items), items[0][0], fsum(x[1] for x in items), fsum(x[2] for x in items)]
            for (fuel, action), items in sorted(grouped.items())]


def split_margin(q, entries):
    """Terms are direct updates at the row. Targets can contain indirect borrowing."""
    if q is None:
        if entries:
            raise ValueError("missing row has updates")
        return dict(kind="unvisited", first=0, second=None, gap=None, own=None, other=None)
    if len(q) != 3 or not entries or not all(isfinite(x) for x in q):
        raise ValueError("incomplete launch row")
    for a in range(3):
        touched = [e for e in entries if e[1] == a]
        count = sum(e[2] for e in touched)
        close(fsum(e[4] for e in touched), 1-(1-ALPHA)**count)
        close(fsum(e[5] for e in touched), q[a])
    first, second, _ = sorted(range(3), key=lambda a: -q[a])
    gap = q[first]-q[second]

    def part(exact):
        return fsum(value*(1 if move == first else -1)
                    for f, move, n, t, w, value, *_ in entries
                    if (f == 8) == exact and move in (first, second))

    own, other = part(True), part(False)
    close(own+other, gap)
    return dict(kind="strict" if gap > 0 else "tie", first=first, second=second, gap=gap, own=own, other=other)


def validate_entries(support, entries, height=None):
    q, census = support
    if height is not None:
        approach.verified(height, entries)
    if [x[:3] for x in entries] != census or any(
            len(x) != (6 if height is None else 9) or not (x[2] <= x[3] <= 40000 and 0 <= x[4] <= 1+TOLERANCE
                                                            and abs(x[5]) <= x[4]+TOLERANCE) for x in entries):
        raise ValueError("invalid contribution record")
    return split_margin(q, entries)


def recover(raw, tasks, guard):
    """Read logged actions, including budget truncation. Recalculate every stored table."""
    identify = row_function(raw["fuel"])
    targets = [(h, v, identify(h, v, f)) for h, v, f in CHALLENGE]
    updates = {s: [] for s in targets}
    visits = {s: approach.Visits(s[0]) for s in targets}
    rows = {}
    paid, frame = 0, 1
    snapshots = raw["snapshots"]
    if len(snapshots) != 21 or snapshots[0]["step"] or snapshots[0]["q"]:
        raise ValueError("expected 21 checkpoints from the empty table")
    for k, (bucket, index, moves, outcome) in enumerate(raw["records"]):
        if not k % 128:
            guard()
        h, v, fuel = tasks[bucket][index]
        if not (1 <= h <= 16 and -4 <= v <= 1 and 0 <= fuel <= 24):
            raise ValueError("outside the launch envelope")
        peak = h
        state = h, v, identify(h, v, fuel)
        for j, digit in enumerate(moves, 1):
            a = int(digit)
            if a > min(2, fuel):
                raise ValueError("illegal move in recorded history")
            row = rows.get(state)
            if row is None:
                row = rows[state] = [0., 0., 0.]
            paid += 1
            f = fuel
            fuel -= a
            v += a-1
            h += v
            terminal = ("soft" if v >= -1 else "crash") if h <= 0 else (
                "escape" if h > 40 else "timeout" if j == 24 else "")
            if (j == len(moves)) != (bool(terminal) or paid == 40000) or terminal and terminal != outcome:
                raise ValueError("flight boundary differs from training")
            if not terminal and j == len(moves) and outcome:
                raise ValueError("truncation cannot create an outcome")
            if terminal:
                successor = None
                target = 1. if terminal == "soft" else -1.
            else:
                successor = h, v, identify(h, v, fuel)
                target = GAMMA * max(rows.get(successor, EMPTY)[:fuel+1])
            if state in updates:
                updates[state].append((paid, f, a, target))
                visits[state].observe(f, a, j-1, peak)
            if h > peak:
                peak = h
            row[a] += ALPHA*(target-row[a])
            state = successor
            if not paid % 2000:
                stored = snapshots[frame]
                if stored["step"] != paid or len(stored["q"]) != len(rows):
                    raise ValueError("different checkpoint")
                if any(rows.get((r[0], r[1], r[2])) != r[3:] for r in stored["q"]):
                    raise ValueError("Q update disagrees with an archived checkpoint")
                frame += 1
    if paid != 40000 or frame != 21:
        raise ValueError("incorrect training length")
    return [visits[s].attach(components(updates[s])) for s in targets]


def prepare(timer, *, create=False):
    timer.between()
    root = timer.root
    plan = read_json(root/PLAN)
    ctx = registered_run(timer, "1143")
    lock = locked(ctx)
    expected = dict(schema=1, study="1145", training="1143", targets=list(map(list, CHALLENGE)),
                    methods=STRESS, steps=40000, students=480, dyads=48, learning_rate=ALPHA,
                    discount=GAMMA, tolerance=TOLERANCE, bytes=285000)
    if (plan != expected or ctx.cfg["order"] != STRESS or len(lock["files"]) != 48
            or ctx.cfg["student"]["alpha"] != ALPHA or ctx.cfg["student"]["gamma"] != GAMMA):
        raise ValueError("unexpected SC attribution plan")
    folder = root/"runs/1145"
    manifest = envelope(dict(plan=plan, jobs=ctx.meta["jobs"], inputs={k: hash_file(root/k) for k in INPUTS}))
    file = folder/"manifest.json"
    fresh = create and not file.is_file()
    if (folder.is_symlink() or (folder/"parts").is_symlink() or file.is_symlink()
            or fresh and any((folder/s).exists() for s in ("parts", "summary.json"))):
        raise ValueError("unexpected update archive")
    if fresh and timer.used_bytes+plan["bytes"] >= RAW_LIMIT:
        raise Pause("not enough room for the training update records")
    store(file, manifest, timer, create=fresh)
    if create:
        print("Bound 1145", len(lock["files"]), "training batches", manifest["digest"], flush=True)
    return ctx, lock, folder, manifest


def produce(timer, ctx, group, registered, digest):
    start = perf_counter()
    lessons = pools(timer.root, ctx.data, group[0], "train")
    rows = []

    def observer(job, history, details, donor):
        reference = registered[len(rows)]
        if (donor is not None or (job[2], job[1]) != (reference["method"], reference["seed"])
                or proof(details) != reference["digest"]):
            raise ValueError("training history changed")
        rows.append(recover(history, lessons, timer.check))

    practice(ctx, group, lessons, timer.check, reference=True, watch=observer)
    return envelope(dict(key=label(group), manifest=digest, contributions=rows, peak=working_set_peak(),
                         seconds=perf_counter()-start, python=sys.version.split()[0],
                         finished=datetime.now().astimezone().isoformat(timespec="seconds")))


def validate(record, key, identity, registered):
    verify(record)
    if (record["key"] != key or record["manifest"] != identity or not 0 < record["seconds"] < 165
            or record["peak"] is not None and not 0 < record["peak"] < 1000000000):
        raise ValueError("changed training attribution")
    for row, material in zip(registered, record["contributions"], strict=True):
        for target, census, contributions in zip(CHALLENGE, row["support"], material, strict=True):
            validate_entries(census, contributions, target[0])


class Findings:
    """Account for all source updates without attaching an evaluation outcome."""

    def __init__(self, browser=None):
        self.browser = browser
        self.cases = []
        self.deposits = []
        self.totals = {m: {str(h): Counter() for h, _, _ in CHALLENGE} for m in STRESS}

    def add(self, split, registered, materials):
        for row, two in zip(registered, materials, strict=True):
            method = row["method"]
            seed = row["seed"]
            member = split, seed, method
            payload = []
            for target, support, entries in zip(CHALLENGE, row["support"], two, strict=True):
                q, _ = support
                cell = self.totals[method][str(target[0])]
                info = validate_entries(support, entries, target[0])
                direct, later, depth, peak = approach.counts(entries)
                first, second = info["first"], info["second"]
                n = sum(x[2] for x in entries)
                at_fuel = sum(x[2] for x in entries if x[0] == 8)
                chosen = sum(x[2] for x in entries if x[1] == first)
                same = sum(x[2] for x in entries if x[1] == first and x[0] == 8)
                strong = info["kind"] == "strict"
                cell.update(n=1, updates=n, exact_updates=at_fuel, exact_seen=int(at_fuel > 0),
                            assigned=direct, arrived=later, with_assigned=int(direct > 0),
                            with_arrived=int(later > 0), only_arrived=int(later > 0 and not direct),
                            strict=int(strong), tie=int(info["kind"] == "tie"), absent=int(q is None),
                            strict_no_attempt=int(strong and not chosen), strict_no_exact=int(strong and not at_fuel),
                            strict_no_exact_choice=int(strong and not same),
                            other_positive_own_not=int(strong and info["own"] <= TOLERANCE
                                                        and info["other"] > TOLERANCE))
                self.cases.append([*member, *target, info["kind"], first, second, info["gap"], info["own"],
                                   info["other"], n, at_fuel, chosen, same, direct, later, depth, peak])
                for item in entries:
                    self.deposits.append([*member, *target, *item])
                if self.browser is not None:
                    payload.append([info["own"], info["other"], entries])
            if self.browser is not None:
                view = self.browser[split]
                members = view.setdefault("contributions", {}).setdefault(method, [])
                if view["seeds"][len(members)] != seed or view["support"][method][len(members)] != row["support"]:
                    raise ValueError("misaligned contribution records")
                members.append(payload)

    def stats(self):
        if len(self.cases) != 960 or any(r["n"] != 96 for b in self.totals.values() for r in b.values()):
            raise ValueError("missing training evidence for the paired starts")
        return dict(totals=self.totals, cases=len(self.cases), components=len(self.deposits),
                    updates=sum(x[8] for x in self.deposits))

    def files(self):
        keys = ["split", "seed", "method", "h", "v", "f"]
        margins = keys+["kind", "chosen", "runner_up", "gap", "from_fuel_8", "from_other_levels",
                        "updates", "at_fuel_8", "chosen_tries", "chosen_at_fuel_8", "at_launch", "in_flight",
                        "min_prefix", "min_peak"]
        columns = keys+["actual_fuel", "action", "attempts", "last_step", "weight", "contribution",
                        "at_launch", "min_prefix", "min_peak"]
        return {"support_margins.csv": table(margins, self.cases),
                "support_updates.csv": table(columns, self.deposits)}


def execute(timer, *, resume=False, check=False, limit=None, browser=None):
    return collect(timer, *prepare(timer), resume=resume, check=check, limit=limit,
                   results=Findings(browser), command="python tools/support_credit.py run --resume --minutes 25",
                   produce=produce, validate=validate)


def include(timer, replay, payloads):
    """Reports can include a completely verified archive. Never initiate a replay."""
    path = timer.root/"runs/1145/summary.json"
    if not path.is_file():
        return None
    summary, rolls = execute(timer, check=True, browser=replay["SC"]["roster"])
    payloads.update(rolls.files())
    return {k: v for k, v in summary.items() if k != "files"}
