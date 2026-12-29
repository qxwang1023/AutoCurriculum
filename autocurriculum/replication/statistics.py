"""The only confirmatory calculation. One equal weight per complete paired split."""
from dataclasses import asdict
from hashlib import sha256
from math import lcm
from random import Random
from struct import Struct

from .enrollment import NAMES, WIDTHS, require
from .evidence import INDEX, TRAIN, VERIFY

LCM = lcm(*WIDTHS)
WEIGHTS = tuple(LCM // n for n in WIDTHS)
PERSON = 5 * LCM
SPLIT = 20 * PERSON
DEN = len(NAMES) * SPLIT


def signs(integers):
    return [sum(x > 0 for x in integers), sum(x == 0 for x in integers), sum(x < 0 for x in integers)]


def individual(buckets):
    """The all-six test was applied within a launch before producing each count."""
    live = peer = net = 0
    for (a, b), w, n in zip(buckets, WEIGHTS, WIDTHS, strict=True):
        require(type(a) is type(b) is int and 0 <= a <= n and 0 <= b <= n,
                "invalid paired bucket counts")
        live += a*w
        peer += b*w
        net += (a-b)*w
    require(net == live-peer, "unpaired endpoint")
    return live, peer, net


def split_counts(people):
    require(len(people) == 20, "incomplete split")
    rows = [individual(buckets) for buckets in people]
    a, b, net = map(sum, zip(*rows, strict=True))
    return dict(live=a, peer=b, delta=net, signs=signs([r[-1] for r in rows]))


def resample(deltas, spec, check):
    require(len(deltas) == spec["size"] == 36 and all(type(d) is int for d in deltas),
            "bootstrap needs 36 paired integer totals")
    rng = Random(spec["seed"])
    indices, values = sha256(), sha256()
    pack = Struct(">q").pack
    totals = []
    for i in range(spec["draws"]):
        if i % 512 == 0:
            check()
        draw = rng.choices(range(36), k=36)
        indices.update(bytes(draw))
        total = sum(deltas[j] for j in draw)
        totals.append(total)
        values.update(pack(total))
    require(indices.hexdigest() == spec["indices_sha256"], "different draw sequence from 032")
    totals.sort()
    lo, hi = spec["ranks_zero_based"]
    return dict(interval=[totals[lo], totals[hi]], indices=indices.hexdigest(),
                sums=values.hexdigest(), draws=len(totals), ranks=[lo, hi])


def verdict(interval, counts, matched, threshold=27):
    """Retain 032's three-way decision and give the exact reason for this replication."""
    lo, hi = interval
    wins, ties, losses = counts
    require(type(matched) is bool and type(lo) is type(hi) is int and lo <= hi
            and all(type(n) is int and n >= 0 for n in counts) and wins+ties+losses == 36
            and threshold == 27, "invalid decision inputs")
    if not matched:
        return "unresolved", "inadequate_control"
    if lo > 0:
        if wins >= threshold:
            return "gain", "replicated"
        return "unresolved", "mean_only_no_replication"
    if hi < 0:
        if losses >= threshold:
            return "loss", "opposite_direction"
        return "unresolved", "negative_mean_only"
    return "unresolved", "inconclusive"


def primary(store):
    """Use only completed integer receipts and the verified practice gate."""
    timer = store.timer
    spec = store.study.plan["primary"]
    limits = store.study.plan["match"]
    with timer.batch():
        require(INDEX in store.data, "no inference on an incomplete panel")
        store.unchanged()
        gate = store.gate()
        rows = []
        for name in NAMES:
            timer.check()
            digest, people = store.outcome(name)
            _, regional = store.training(name)
            rows.append(dict(split=name, history=digest.hex(), gate=asdict(regional),
                             matched=regional.passes(limits), **split_counts(people)))
        deltas = [r["delta"] for r in rows]
        counts = signs(deltas)
        students = [sum(col) for col in zip(*(r["signs"] for r in rows), strict=True)]
        a, b = [sum(row[k] for row in rows) for k in ("live", "peer")]
        require(sum(deltas) == a-b and sum(students) == 720, "unpaired panel")
    with timer.batch():
        sampled = resample(deltas, spec["resampling"], timer.check)
        matched = gate.passes(limits)
        decision, reason = verdict(sampled["interval"], counts, matched, spec["minimum_wins"])
        return dict(live=a, peer=b, delta=a-b, denominator=DEN, split_denominator=SPLIT,
                    signs=counts, student_signs=students, practice=asdict(gate), matched=matched,
                    matched_splits=sum(row["matched"] for row in rows),
                    decision=decision, reason=reason, bootstrap=sampled, rows=rows,
                    evidence={k: store.tags[k].hex() for k in (TRAIN, VERIFY, INDEX)})
