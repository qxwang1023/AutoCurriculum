"""Replay each training event independently of the acting teacher and student."""
from collections import Counter
from importlib import import_module

from ..codec import fingerprint
from ..feedback.learner import module_name
from ..feedback.witness import Witness
from ..practice.independent import Independent
from .decoding import row_function


def witness(cfg, job, sizes, tape):
    arm = cfg["arms"][job[2]]
    if arm["mode"] != "live":
        return Witness(cfg, job, sizes, tape)
    if arm["rule"]["kind"] == "bridge":
        return Independent(cfg, job, sizes, tape)
    name = module_name("audit", arm["rule"]["kind"])
    return import_module("." + name, __package__).Reviewer(cfg, job, sizes, tape)


def accumulate(counts, trajectory, won):
    """Counts for fuel fitting. Condition only on recorded, completed training flights.

    For each chosen action keep attempts, successes, attempts with no subsequent
    exploration and the corresponding successes. The action itself may be exploratory.
    """
    clean = True
    for h, v, f, a, explored in reversed(trajectory):
        if f >= 4:
            key = (h, v, f)
            if key not in counts:
                counts[key] = [0] * 12
            row = counts[key]
            j = a * 4
            row[j] += 1
            row[j+1] += won
            if clean:
                row[j+2] += 1
                row[j+3] += won
        clean = clean and not explored


def inspect(cfg, job, tasks, raw, tape, guard):
    """Recompute all proposals, actions, dynamics, outcomes and binary64 snapshots."""
    arm = cfg["arms"][job[2]]
    key_of = row_function(arm["fuel"])
    observer = witness(cfg, job, list(map(len, tasks)), tape)
    if (raw["seed"] != job[1] or raw["method"] != job[2] or raw["steps"] != cfg["steps"]
            or raw["fuel"] != arm["fuel"] or len(raw["snapshots"]) != 21
            or len(raw["decisions"]) != 21 or raw["decisions"][0] is not None):
        raise ValueError("incorrect student identity or snapshots")
    alpha = cfg["student"]["alpha"]
    gamma = cfg["student"]["gamma"]
    fit = cfg["number"] == "1001" and job[2] == "clock"
    stats, q, hashes = {}, {}, []
    tick = 0

    def checkpoint(j):
        guard()
        frame = raw["snapshots"][j]
        values = [[*s, *q[s]] for s in sorted(q)]
        digest = fingerprint(values)
        if (frame["step"] != j*2000 or frame["label"] != "regular"
                or digest != fingerprint(frame["q"])):
            raise ValueError(f"incorrect Q checkpoint {j}")
        hashes.append(digest)
        if j:
            observer.checkpoint(raw["decisions"][j])

    checkpoint(0)
    for k, (b, i, text, result) in enumerate(raw["records"]):
        if (not 0 <= b < 5 or not 0 <= i < len(tasks[b]) or tick >= 40000
                or not 1 <= len(text) <= 24):
            raise ValueError("invalid training launch")
        observer.draw(tick, b, i, k)
        h, v, f = tasks[b][i]
        end = ""
        trajectory = []
        for j, char in enumerate(text, 1):
            a = ord(char) - 48
            if end or tick >= 40000 or not 0 <= a <= min(f, 2):
                raise ValueError("impossible training action")
            key = h, v, key_of(h, v, f)
            if key not in q:
                q[key] = [0., 0., 0.]
            row = q[key]
            before = observer.explored
            observer.action(tick, h, v, f, a, row)
            if fit:
                trajectory.append((h, v, f, a, observer.explored != before))
            tick += 1
            h, v, f = h+v+a-1, v+a-1, f-a
            if h <= 0:
                end = "soft" if v >= -1 else "crash"
            elif h > 40:
                end = "escape"
            elif j == 24:
                end = "timeout"
            if end:
                target = 1. if end == "soft" else -1.
            else:
                nxt = q.get((h, v, key_of(h, v, f)))
                target = 0. if nxt is None else gamma*max(nxt[:f+1])
            row[a] += alpha*(target-row[a])
            if tick % 2000 == 0:
                checkpoint(tick//2000)
        if result != end or not end and tick < 40000:
            raise ValueError("unverified flight ending")
        if end:
            observer.finish(b, i, end == "soft")
            if fit:
                accumulate(stats, trajectory, int(end == "soft"))
    reasons = dict(getattr(observer, "reasons", Counter()))
    if (tick != 40000 or len(hashes) != 21 or observer.stats["draws"] != len(raw["records"])
            or arm["mode"] == "live" and sum(reasons.values()) != len(raw["records"])):
        raise ValueError("incomplete independent inspection")
    proof = dict(q=fingerprint(hashes), explored=observer.explored, counts=dict(observer.stats),
                 reasons=reasons, view=observer.view if arm["mode"] == "live" else None)
    return proof, stats
