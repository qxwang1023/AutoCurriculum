"""Verify 1150 from the raw bytes using fractions and uniform variates.

Uses the project for the CPU lock and accounting only. Does not import any
1150 experiment code, load persisted grades into training, or train students.
"""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import ceil, floor, isfinite, lcm
from pathlib import Path
from random import Random
from struct import unpack
from time import monotonic
import argparse
import json
import os
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak

WIDTHS = 107, 89, 71, 53, 35
UNIT = lcm(*WIDTHS)*100
FULL = UNIT*36
PREFIX = b"AutoCurriculum/1150/1\0"
NH = tuple(f"NH{i:02d}" for i in range(1, 37))
OLD = tuple(f"SH{i:02d}" for i in range(1, 37))
REGISTRATION = {
    "configs/replication.json": "1a616bdb94ce811f872c34a311b2f6ae0250815baedd5e8e3864c1961830d1d3",
    "configs/replication-roster.json": "edc8ed0e977b3568abeb640165139548636e3ba83ae36138322cf52dfc895970",
    "docs/replication-protocol.md": "889f5b79820b228a91c088a510dce3ec94b857db4aaf7e2dfb6db5edb1c8b139",
    "docs/replication-enrollment.md": "b078a4d799385fa74f9cd4193705d5c8ab0489433640e347e1fea7c640c2370f",
}


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf8")


def verified(root, name, expected):
    data = (root / name).read_bytes()
    ensure(sha256(data).hexdigest() == expected, "input digest " + name)
    return data


def baseline_inventory(root):
    path = "versions/032/manifest.json"
    digest = "7cabb758a15a17b7e979e5fc9ccd8c5fccaef89d2f2ed22e180bbe5f8307f49c"
    return json.loads(verified(root, path, digest))


def identify(root, timer):
    """Recreate the dependency graph from the published binary specification."""
    base = baseline_inventory(root)
    for name, digest in REGISTRATION.items():
        verified(root, name, digest)
    old = {name: h for name, h in base["sources"].items()
           if name.startswith("autocurriculum/") and name.endswith(".py")}
    for key in ("configs/support.json", "configs/support/1127.json", "configs/retention.json"):
        old[key] = base["sources"][key]
    for group, stems in (("1100", ["manifest"]), ("1142", ["config", "manifest", "lock", "scores"]),
                         ("1148/audit", ["index"]), ("1148/replay", ["index"]),
                         ("1149", ["manifest", "index"])):
        for key in stems:
            name = "runs/" + group + "/" + key + ".json"
            old[name] = base["records"][name]
    for i, (name, digest) in enumerate(old.items()):
        if i % 16 == 0:
            timer.check()
        verified(root, name, digest)
    modules = {}
    for key in "__init__ enrollment protocol practice evidence flights statistics workflow".split():
        raw = (root / "autocurriculum/replication" / (key + ".py")).read_bytes()
        modules[key] = sha256(raw).hexdigest()
    bundle = dict(registration="f72ccf69d8c6721b1bce7bd2baba8ec9e830518c",
                  clarification="4d3a20e5caa09424e9942e229d5b02e0869a2fc5",
                  inputs=REGISTRATION, base=sha256(canonical(old)).hexdigest(), modules=modules)
    return sha256(canonical(bundle)).digest()


def match(fields):
    ensure(len(fields) == 6 and all(isfinite(q) and 0 <= q <= 1 for q in fields), "invalid gate")
    return (fields[0] <= .03 and fields[1] <= .015 and fields[2] <= .03 and fields[3] <= .015
            and fields[4] >= .97 and fields[5] <= .03)


def receipts(root, program, guard):
    """Read primary files sequentially. A damaged file never supplies a count."""
    path = root / "runs/1150"
    last = bytes(32)
    tags = {}
    extra = {f"F{i:02d}.bin" for i in range(1, 7)} | {"clock.bin", "clock-verified.bin", "clock-index.bin"}
    optional = extra | {"."+key+".tmp" for key in extra}

    def record(name, marker, length):
        nonlocal last
        guard()
        file = path / name
        ensure(file.is_file() and not file.is_symlink() and file.stat().st_size == length, name)
        raw = file.read_bytes()
        body = raw[:-32]
        expected = sha256(PREFIX + program + name.encode("ascii") + b"\0" + last + body).digest()
        ensure(len(raw) == length and body.startswith(marker) and expected == raw[-32:],
               "broken record " + name)
        last = raw[-32:]
        tags[name] = last
        return body[len(marker):]

    ensure(record("manifest.bin", b"R150", 68) == program, "wrong program")
    training, fragments, gates = sha256(), sha256(), []
    for i in range(1, 37):
        raw = record(f"T{i:02}.bin", bytes([i]), 113)
        training.update(last)
        fragments.update(raw[:32])
        gates.append(unpack(">6d", raw[32:]))
        match(gates[-1])
    ensure(record("training.bin", b"T150", 68) == training.digest(), "incomplete training")
    seal = record("verified.bin", b"V150", 116)
    ensure(seal[:32] == fragments.digest(), "incomplete reconstruction")
    overall = unpack(">6d", seal[32:])
    match(overall)
    scores, counts, words = sha256(), [], []
    for i in range(1, 37):
        raw = record(f"Y{i:02}.bin", bytes([i]), 265)
        words.append(raw[:32].hex())
        counts.append(raw[32:])
        scores.update(last)
    ensure(record("index.bin", b"Y150", 68) == scores.digest(), "incomplete scoring")
    names = set(p.name for p in path.iterdir()) - optional
    ensure(names == set(tags) and sum((path / name).stat().st_size for name in names) == 13928,
           "unexpected primary evidence")
    return counts, words, gates, overall, {k: v.hex() for k, v in tags.items()}


def signs(rows):
    return [sum(d > 0 for d in rows), sum(d == 0 for d in rows), sum(d < 0 for d in rows)]


def fractions(block):
    """Calculate one student's five fractions before taking the paired mean."""
    ensure(len(block) == 200, "wrong number of bucket cells")
    a, b, changes = [], [], []
    for index in range(20):
        individual = block[10*index:10*index+10]
        for arm, out in enumerate((a, b)):
            rates = [Fraction(hit, width) for hit, width in zip(individual[arm::2], WIDTHS, strict=True)]
            ensure(all(0 <= r <= 1 for r in rates), "bucket outside its range")
            out.append(sum(rates)/5)
        changes.append(a[-1]-b[-1])
    return sum(a)/20, sum(b)/20, sum(changes)/20, signs(changes)


def integer(fraction, scale):
    x = fraction * scale
    ensure(x.denominator == 1, "incorrect scale")
    return x.numerator


def interval(changes, guard):
    """Use uniforms and multiplicities, with ranks computed from exact fractions."""
    values = [integer(d, UNIT) for d in changes]
    ensure(len(values) == 36, "incomplete panel")
    rng = Random(2612281149)
    draws = []
    sequence, sums = sha256(), sha256()
    for j in range(64000):
        if j % 256 == 0:
            guard()
        indices = bytes(floor(36*rng.random()) for _ in range(36))
        sequence.update(indices)
        value = sum(count * values[i] for i, count in Counter(indices).items())
        sums.update(value.to_bytes(8, "big", signed=True))
        draws.append(value)
    ensure(sequence.hexdigest() == "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f",
           "incorrect 032 draws")
    draws.sort()
    left, right = floor(Fraction(63999, 40)), ceil(Fraction(63999*39, 40))
    return [draws[left], draws[right]], sums.hexdigest()


def analysis(blocks, adequate, guard):
    a, b, d, students = zip(*map(fractions, blocks), strict=True)
    win, tie, lose = signs(d)
    bounds, h = interval(d, guard)
    result = "unresolved"
    if adequate and win >= 27 and bounds[0] > 0:
        result = "gain"
    if adequate and lose >= 27 and bounds[1] < 0:
        result = "loss"
    left, right, net = (integer(sum(row)/36, FULL) for row in (a, b, d))
    ensure(left-right == net, "lost pairing")
    return dict(live=left, peer=right, delta=net, denominator=FULL, interval=bounds, sums=h,
                signs=[win, tie, lose], student_signs=list(map(sum, zip(*students, strict=True))),
                decision=result, matched=adequate, split=[integer(x, UNIT) for x in d])


def historical(root, timer):
    base = baseline_inventory(root)
    blocks = []
    for name in OLD:
        with timer.batch():
            key = "runs/1148/replay/"+name+".bin"
            signed = verified(root, key, base["records"][key])
            header, body = signed.split(b"\n", 1)
            decoded = zlib.decompress(body)
            ensure(sha256(decoded).hexdigest() == json.loads(header)["sha"], "historical miss file")
            info = json.loads(decoded)
            block = bytearray([v for n in WIDTHS for v in (n, n)]*20)
            for side, arm in enumerate(("live", "peer")):
                indices = set()
                ensure(info[arm]["checks"]["flights"] == 7100, "old population")
                for ix, word in info[arm]["misses"]:
                    ensure(0 <= ix < 7100 and ix not in indices and 0 < word <= 65535,
                           "invalid historical miss")
                    indices.add(ix)
                    if (word & 1) or (word >> 11):
                        seed, pos = divmod(ix, 355)
                        b = sum(pos >= mark for mark in (107, 196, 267, 320))
                        block[seed*10+b*2+side] -= 1
            blocks.append(bytes(block))
    with timer.batch():
        result = analysis(blocks, True, timer.check)
        key = "report/retention.json"
        old = json.loads(verified(root, key, base["outputs"][key]))["summary"]["primary"]
        for field, equivalent in (("live", "a"), ("peer", "b"), ("delta", "delta"),
                                  ("interval", "interval"), ("signs", "signs"), ("split", "split")):
            ensure(old[equivalent] == result[field], "historical endpoint " + field)
        return result


def describe(label, info):
    def pct(n):
        return round(100*n/FULL, 9)
    print(label, "live and peer %", pct(info["live"]), pct(info["peer"]),
          "gap pp", pct(info["delta"]), "95%", list(map(pct, info["interval"])),
          "split W/T/L", info["signs"], "student W/T/L", info["student_signs"],
          "gate", info["matched"], "decision", info["decision"])


def compare(expected, actual, gates, words, tags):
    for key in ("live", "peer", "delta", "denominator", "signs", "student_signs", "decision", "matched"):
        ensure(expected[key] == actual[key], "summary mismatch " + key)
    ensure(expected["bootstrap"]["interval"] == actual["interval"]
           and expected["bootstrap"]["sums"] == actual["sums"], "bootstrap mismatch")
    for name in ("training.bin", "verified.bin", "index.bin"):
        ensure(tags[name] == expected["evidence"][name], "evidence mismatch")
    for i, row in enumerate(expected["rows"]):
        ensure(row["delta"] == actual["split"][i] and row["split"] == NH[i]
               and row["matched"] == match(gates[i]) and row["history"] == words[i],
               "split mismatch " + NH[i])
    ensure(len(expected["rows"]) == 36, "missing split in summary")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-only", action="store_true")
    parser.add_argument("--report", action="store_true", help="also compare the distributed 1150 summary")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    if args.old_only and args.report:
        parser.error("the report comparison needs complete NH evidence")
    start = monotonic()
    timer = ReplayBudget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        old = historical(ROOT, timer)
        describe("SH 032", old)
        if not args.old_only:
            with timer.batch():
                program = identify(ROOT, timer)
                blocks, words, gates, all_gates, tags = receipts(ROOT, program, timer.check)
                result = analysis(blocks, match(all_gates), timer.check)
                if args.report:
                    published = json.loads((ROOT / "report/replication.json").read_bytes())
                    compare(published["primary"], result, gates, words, tags)
            describe("NH 033", result)
            print("Matched splits", sum(map(match, gates)), "program", program.hex())
            print("Signed integer totals", result["sums"])
    print("Independent arithmetic complete. Wall s", round(monotonic()-start, 3),
          "max batch", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()
