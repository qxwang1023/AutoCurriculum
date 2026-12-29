"""Recover paid practice and reciprocal transfer directly from independent episode logs.

Use no 032 schedule, accounting or distance functions. Keep a byte for each
paid tick only until the checks for the current pair are complete.
"""
from collections import Counter
from hashlib import sha256
from itertools import chain, cycle, islice
import json


POOLS = (322, 267, 214, 161, 108)
ENDINGS = {"crash", "soft", "timeout", "escape"}


def insist(ok, message):
    if not ok:
        raise ValueError(message)


def identity(pairs):
    return sha256(json.dumps(pairs, separators=(",", ":")).encode("ascii")).hexdigest()


def ledger(records):
    """One-based bucket codes, with zero reserved for a step without a new launch."""
    insist(1 <= len(records) <= 40000, "invalid number of launches")
    paid, drawn = bytearray(), bytearray()
    wins = [0]*5
    tape = []
    cut = 0
    for k, (b, i, acts, outcome) in enumerate(records):
        insist(type(b) is type(i) is int and 0 <= b < 5 and 0 <= i < POOLS[b], "unknown practice task")
        insist(type(acts) is str and 1 <= len(acts) <= 24 and not (set(acts)-set("012"))
               and len(paid)+len(acts) <= 40000, "invalid interaction charge")
        if outcome == "":
            insist(k+1 == len(records) and len(acts) < 24, "illegal cut")
            cut = len(acts)
        else:
            insist(outcome in ENDINGS and (outcome != "timeout" or len(acts) == 24),
                   "unrecognized terminal")
        paid.extend(bytes([1+b])*len(acts))
        drawn.append(1+b)
        drawn.extend(bytes(len(acts)-1))
        tape.append((b, i))
        wins[b] += outcome == "soft"
    insist(len(paid) == len(drawn) == 40000, "incomplete charge")

    def windows(stream):
        return [[stream.count(b, offset, offset+2000) for b in range(1, 6)]
                for offset in range(0, 40000, 2000)]

    summary = dict(paid=windows(paid), draws=windows(drawn), wins=wins, distinct=len(set(tape)),
                   episodes=len(records)-int(cut != 0), cut=cut, tape=identity(tape))
    return tape, summary


def reciprocal(donor, recipient, lengths, seed):
    """Check ordered prefix and cycled tail, then compare empirical masses by intersection."""
    m, n = len(donor), len(recipient)
    insist(m and n and len(lengths) == n and all(type(v) is int and 0 < v <= 24 for v in lengths),
           "invalid exchange lengths")
    expected = chain(donor, cycle(donor[-256:]))
    insist(all(x == y for x, y in zip(islice(expected, n), recipient, strict=True)),
           "wrong launch or tail order")
    source, learned = Counter(donor), Counter(recipient)
    shared = sum(min(n*times, m*learned[key]) for key, times in source.items())
    insist(0 <= shared <= n*m, "invalid common mass")
    return dict(donor=seed, source=identity(donor), donor_draws=m, draws=n,
                padded=max(0, n-m), unused=max(0, m-n),
                overlap=min(m, n)/max(m, n), task_tv=(m*n-shared)/(m*n),
                common_steps=sum(lengths[:m]), tail_steps=sum(lengths[m:]))


def inspect(pair, logs, rows):
    """Require the same charge, lesson, donor and task variation for every learner."""
    _, first, second = pair
    arms = ("clock",) if len(logs) == 2 else ("live", "peer")
    jobs = [(arm, i) for arm in arms for i in (first, second)]
    insist(first != second and len(logs) == len(jobs) == len(rows), "incomplete practice pair")
    suppliers = {}
    for (method, seed), raw, row in zip(jobs, logs, rows, strict=True):
        insist((method, seed) == (raw["method"], raw["seed"]) == (row["method"], row["seed"])
               and raw["steps"] == 40000, "practice identity")
        tape, accounting = ledger(raw["records"])
        for field, value in accounting.items():
            insist(value == row[field], "practice accounting mismatch " + field)
        if method == "peer":
            origin = second if seed == first else first
            lengths = [len(r[2]) for r in raw["records"]]
            cross = reciprocal(suppliers.pop(origin), tape, lengths, origin)
            insist(row["peer"] == cross, "reciprocal transfer disagreement")
        else:
            insist("peer" not in row, "unexpected partner")
            if method == "live":
                suppliers[seed] = tape
    insist(not suppliers, "unused practice donor")
