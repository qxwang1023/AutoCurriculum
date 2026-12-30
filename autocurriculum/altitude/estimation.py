"""The single registered 1151 comparison, from the complete index and integer counts."""

from dataclasses import asdict
from hashlib import sha256
from math import lcm
import re

from ..codec import canonical, read_json
from ..replication.enrollment import NAMES, require
from ..replication.statistics import resample, signs, verdict
from .capacity import COMPLETE, HIGH, INDEX, MATCH, PEOPLE, SEQUENCE, WIDTHS
from .evidence import encode_counts
from .protocol import ROOT, plain

CLOSURE = "configs/altitude-closure.json"
LCM = lcm(*WIDTHS)
WEIGHTS = tuple(LCM // w for w in WIDTHS)
SPLIT = PEOPLE * 5 * LCM
DEN = SPLIT * len(NAMES)


def closure(store, commit):
    """A later, separately versioned pointer to the complete committed observations."""
    require(isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit), "invalid index commit")
    store.unchanged()
    require(tuple(store.records) == SEQUENCE and store.pending is None, "need a full ordered 1151 index")
    stream = b"".join(store.records.values())
    require(len(stream) == COMPLETE, "wrong size of completed study")
    return dict(schema=1, study="1151", program=store.program.identity.hex(), index_commit=commit,
                files=len(SEQUENCE), bytes=len(stream), sha256=sha256(stream).hexdigest(),
                index_tag=store.records[INDEX][-32:].hex())


def published(store):
    """Only open the estimate once a complete committed-index reference is available."""
    store.program.unchanged()
    path = ROOT / CLOSURE
    require(plain(path) and path.is_file(), "commit the full index before inspecting the estimate")
    actual = read_json(path)
    require(canonical(actual) == canonical(closure(store, actual["index_commit"])),
            "1151 index differs from its closure")
    return actual


def split(arms):
    encode_counts(arms)
    live, peer = [sum(a * b for a, b in zip(counts, WEIGHTS, strict=True)) for counts in arms]
    net = sum((x - y) * w for x, y, w in zip(*arms, WEIGHTS, strict=True))
    require(net == live - peer and 0 <= min(live, peer) <= max(live, peer) <= SPLIT,
            "invalid paired totals")
    return dict(live=live, peer=peer, delta=net)


def aggregate(observations):
    """Sum unweighted hits only within their original bucket and arm."""
    require(len(observations) == len(NAMES), "missing split counts")
    rows = [dict(split=name, **split(counts)) for name, counts in zip(NAMES, observations, strict=True)]
    buckets = []
    for j, (width, weight) in enumerate(zip(WIDTHS, WEIGHTS, strict=True)):
        a, b = [sum(arms[i][j] for arms in observations) for i in range(2)]
        buckets.append(dict(bucket=j + 1, live=a, peer=b, delta=a-b, weight=weight,
                            denominator=width * PEOPLE * len(NAMES)))
    totals = {key: sum(row[key] for row in rows) for key in ("live", "peer", "delta")}
    require(all(totals[k] == sum(b["weight"] * b[k] for b in buckets) for k in totals)
            and totals["delta"] == totals["live"] - totals["peer"]
            and all(b["weight"] * b["denominator"] * 5 == DEN for b in buckets),
            "split and bucket totals disagree")
    return dict(**totals, denominator=DEN, split_denominator=SPLIT, rows=rows, buckets=buckets)


def decision(deltas, spec, guard):
    """Caller must verify matching. A constant nonzero panel keeps the registered rule."""
    require(len(deltas) == 36 and all(type(d) is int and -SPLIT <= d <= SPLIT for d in deltas),
            "invalid panel of signed integer differences")
    sampled = resample(deltas, spec["resampling"], guard)
    counts = signs(deltas)
    call, reason = verdict(sampled["interval"], counts, True, spec["minimum_wins"])
    flat = len(set(deltas)) == 1
    if flat:
        require(sampled["interval"] == [sum(deltas)] * 2, "constant differences require point interval")
    return dict(signs=counts, bootstrap=sampled, no_variation=flat, decision=call, reason=reason)


def primary(store):
    timer = store.timer
    old = store.program.previous
    with timer.batch():
        release = published(store)
        plan = store.program.plan
        limits = plan["match"]
        gate = old.gate()
        matched = sum(old.training(name)[1].passes(limits) for name in NAMES)
        require(gate.passes(limits) and matched == len(NAMES), "inadequate practice control")
        observed = aggregate(store.counts())
        deltas = [row["delta"] for row in observed["rows"]]
        evidence = dict(closure=release, practice=store.records[MATCH][-32:].hex(),
                        high=[store.records[key][-32:].hex() for key in HIGH])
    with timer.batch():
        result = decision(deltas, plan["primary"], timer.check)
        require(published(store) == release, "the closure changed during inference")
        return dict(**observed, **result, matched=True, matched_splits=matched,
                    practice=asdict(gate), evidence=evidence)
