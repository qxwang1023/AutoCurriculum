"""Compact, deterministic training evidence independent of timings."""
from base64 import b64decode, b64encode
from collections import Counter
from math import isfinite
from struct import pack, unpack
import zlib

from ..adapt.decoding import row_function
from ..codec import fingerprint, hash_bytes
from ..precision.policies import winners
from .registry import CHALLENGE


def windows(draws, paid):
    """Preserve every count. Each paid window has a known sum of 2,000."""
    if (len(draws) != 20 or len(paid) != 20
            or any(len(w) != 5 or min(w) < 0 or sum(w) != 2000 for w in paid)
            or any(len(w) != 5 or min(w) < 0 or not 1 <= sum(w) <= 2000 for w in draws)):
        raise ValueError("invalid practice counts")
    a = [v for w in draws for v in w]
    b = [v for w in paid for v in w[:4]]
    fmt = "<100B80H" if max(a) < 256 else "<180H"
    data = pack(fmt, *a, *b)
    return b64encode(zlib.compress(data, 6)).decode("ascii")


def recover(text):
    data = zlib.decompress(b64decode(text, validate=True))
    if len(data) not in (260, 360):
        raise ValueError("invalid practice window length")
    values = unpack("<100B80H" if len(data) == 260 else "<180H", data)
    draws = [list(values[j:j+5]) for j in range(0, 100, 5)]
    paid = [list(values[j:j+4]) for j in range(100, 180, 4)]
    for w in paid:
        last = 2000-sum(w)
        if last < 0:
            raise ValueError("more than 2,000 steps in a window")
        w.append(last)
    if any(not 1 <= sum(w) <= 2000 for w in draws):
        raise ValueError("invalid number of draws")
    return draws, paid


def proof(row):
    """Bind the entire audit, numerical snapshots, decisions and action sequences."""
    data = zlib.decompress(b64decode(row["policy"], validate=True))
    return fingerprint(dict(row, policy=hash_bytes(data)))


def compact(row):
    info = [proof(row), windows(row["draws"], row["paid"]), row["cut"], row["distinct"],
            row["wins"], row["explored"], row["reasons"]]
    if "peer" in row:
        p = row["peer"]
        scale = 2*p["donor_draws"]*p["draws"]
        units = round(p["task_tv"]*scale)
        if units/scale != p["task_tv"]:
            raise ValueError("irreversible task-share encoding")
        info.append([p["donor_draws"], units, p["tail_steps"]])
    return info


def expand(cfg, method, seed, data):
    arm = cfg["arms"][method]
    if len(data) != 7+int(arm["mode"] == "yoked"):
        raise ValueError("missing or unexpected exchange data")
    digest, text, cut, distinct, wins, explored, reasons = data[:7]
    draws, paid = recover(text)
    total = sum(map(sum, draws))
    episodes = total-int(bool(cut))
    if (len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
            or not 0 <= cut < 24 or not 0 < distinct <= min(total, 1072)
            or not 0 <= explored <= 40000 or len(wins) != 5 or min(wins) < 0
            or sum(wins) > episodes or episodes <= 0 or any(n < 0 for n in reasons.values())
            or sum(reasons.values()) != (total if arm["mode"] == "live" else 0)):
        raise ValueError("invalid student evidence")
    row = dict(method=method, seed=seed, digest=digest, cut=cut, distinct=distinct, wins=wins,
               episodes=episodes, draws=draws, paid=paid, explored=explored, reasons=reasons)
    if arm["mode"] == "yoked":
        n, units, tail = data[7]
        if (not 0 < n <= 40000 or not 0 <= units <= 2*n*total
                or not 0 <= tail < 40000 or (total > n) != bool(tail)):
            raise ValueError("invalid exchanged lesson counts")
        row["peer"] = dict(donor_draws=n, draws=total, task_tv=units/(2*n*total),
                           overlap=min(n, total)/max(n, total), padded=max(total-n, 0),
                           unused=max(n-total, 0), tail_steps=tail)
    return row


def inspect_pair(cfg, group, rows):
    expected = [(method, seed) for method in cfg["order"] for seed in group[1:]]
    if expected != [(r["method"], r["seed"]) for r in rows]:
        raise ValueError("incorrect dyad")
    by = {(row["method"], row["seed"]): row for row in rows}
    for row in rows:
        if "peer" in row:
            opposite = group[2] if row["seed"] == group[1] else group[1]
            donor = by[cfg["arms"][row["method"]]["donor"], opposite]
            if row["peer"]["donor_draws"] != donor["episodes"] + bool(donor["cut"]):
                raise ValueError("wrong donor length")


def stress_support(raw, tasks):
    """After training, count the contributions to two rows without a feasibility query."""
    encode = row_function(raw["fuel"])
    keys = [(h, v, encode(h, v, f)) for h, v, f in CHALLENGE]
    visits = {s: Counter() for s in keys}
    for bucket, i, actions, outcome in raw["records"]:
        h, v, f = tasks[bucket][i]
        for d in actions:
            a = int(d)
            if v == -4 and 14 <= h <= 15:
                key = h, v, encode(h, v, f)
                if key in visits:
                    visits[key][f, a] += 1
            v += a-1
            h, f = h+v, f-a
    last = {tuple(r[:3]): r[3:] for r in raw["snapshots"][-1]["q"]}
    details = []
    for key in keys:
        evidence = visits[key]
        scores = last.get(key)
        if bool(evidence) != (scores is not None):
            raise ValueError("row support and actual allocation disagree")
        details.append([scores, [[f, a, n] for (f, a), n in sorted(evidence.items())]])
    return details


def check_support(rows, fuel):
    """A unique maximum need not have a positive number of observed attempts."""
    identify = row_function(fuel)
    expected = []
    for (h, v, f), (scores, evidence) in zip(CHALLENGE, rows, strict=True):
        key = identify(h, v, f)
        if ((scores is None) != (not evidence)
                or scores is not None and (len(scores) != 3 or not all(map(isfinite, scores)))
                or any(not 0 <= q <= 24 or not 0 <= a <= min(q, 2) or n < 1
                       or identify(h, v, q) != key for q, a, n in evidence)
                or len({(q, a) for q, a, n in evidence}) != len(evidence)):
            raise ValueError("invalid evidence for focus state")
        expected.append(winners(key, scores) if scores is not None else 0)
    return expected
