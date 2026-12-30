"""Read and calculate 1151 independently. No flight, training or 1151 package imports.

The old independent reader verifies 1150. The only other project dependencies
are the lock, the memory check and storage accounting.
"""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
from random import Random
import re
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools import replication_endpoint as old

WIDTH = (58, 120, 96, 72, 48)
NAMES = (["plan.bin", "practice.bin"] + ["V%02d.bin" % j for j in range(1, 7)]
         + ["H%02d.bin" % j for j in range(1, 10)] + ["index.bin"])
STEP = lcm(*WIDTH) * 100
DENOMINATOR = 36 * STEP
DOCS = {
    "configs/altitude.json": "5ba260a601a7eb0d0feaedd8640ce2d190d172831ba78a971e59e9f6acd53674",
    "configs/altitude-diagnostics.json": "1386a6f444d3e974be03f21368efcb5d02030af7c7e09e990e13444a4f5d12e7",
    "docs/altitude-protocol.md": "c9c7db5db510c1ef527e4a855f1ee8066ff1081cb92c3d895b7df1619a2bfc39",
    "docs/altitude-protocol.zh-CN.md": "15285911421f04efbb2a0075a54715ad67551dfc4431692f4adaece6dc7ca30d",
}
INDEX_HASH = "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f"


class Clock(ReplayBudget):
    def check(self):
        super().check()
        if self.outer_end is not None and monotonic() >= self.outer_end - 15:
            raise Pause("145 s audit batch")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def blob(root, name):
    path = root / name
    check(path.is_file() and not path.is_symlink() and not getattr(path, "is_junction", lambda: False)(),
          "unavailable input " + name)
    return path.read_bytes()


def identify(root, clock):
    """Independently assemble the SHA-256 input graph and recover the old gate."""
    data = json.loads(blob(root, "configs/altitude-program.json"))
    identity = data.pop("identity")
    check(sha256(old.canonical(data)).hexdigest() == identity
          and data["schema"] == 1 and data["study"] == "1151"
          and data["registration"] == "a7cc57ebb57b0be01b533d4edc0344094671dc3a"
          and re.fullmatch("[a-f0-9]{40}", data["implementation"]) and data["documents"] == DOCS,
          "wrong quantitative program")
    parts = "__init__ grid reverse capacity protocol evidence scoring estimation workflow".split()
    check(set(data["modules"]) == set(parts), "missing quantitative source")
    for key in parts:
        old.verified(root, "autocurriculum/altitude/" + key + ".py", data["modules"][key])
    for key in DOCS:
        old.verified(root, key, DOCS[key])
    base = json.loads(blob(root, "configs/altitude.json"))["base"]
    ledger = json.loads(old.verified(root, base["ledger"], base["ledger_sha256"]))
    old.verified(root, base["inventory"], base["sha256"])
    old.verified(root, "versions/033/source.zip", base["source"])
    for key in ("programs", "references", "raw", "launch_audit"):
        for i, (name, digest) in enumerate(ledger[key].items()):
            if not i % 16:
                clock.check()
            old.verified(root, name, digest)
    first = old.identify(root, clock)
    check(first.hex() == base["practice_program"] == ledger["base_program"], "wrong 1150 program")
    _, _, gates, pooled, tags = old.receipts(root, first, clock.check)
    check(old.match(pooled) and len(gates) == 36 and all(map(old.match, gates)), "inadequate control")
    check(all(tags[key] == value for key, value in ledger["base_tags"].items()), "wrong 1150 receipts")
    return bytes.fromhex(identity), pooled


def prerequisites(root):
    """The old marker, split label and chain suffix are excluded from each T and Y payload."""
    training, outcomes = [], []
    for extension in ("T", "Y"):
        for j in range(1, 37):
            value = blob(root, "runs/1150/%s%02d.bin" % (extension, j))
            (training if extension == "T" else outcomes).append(value[1:-32])
    gate = blob(root, "runs/1150/verified.bin")[4:-32]
    practice = sha256(b"".join(training) + gate).digest()
    comparisons = [a + b for a, b in zip(training, outcomes, strict=True)]
    blocks = [sha256(b"".join(comparisons[j:j+6])).digest() for j in range(0, 36, 6)]
    return [practice] + blocks


def unpack(body):
    """Use explicit base-256 arithmetic for the four ordered sets of ten counts."""
    check(len(body) == 112, "wrong high-altitude record size")
    payload = body[:80]
    entries = [256 * payload[2*j] + payload[2*j+1] for j in range(40)]
    for j, value in enumerate(entries):
        check(value <= 20 * WIDTH[j % 5], "bucket count out of range")
    return [(tuple(entries[j:j+5]), tuple(entries[j+5:j+10])) for j in range(0, 40, 10)]


def receipts(root, code, check_time):
    folder = root / "runs/1151"
    closed = json.loads(blob(root, "configs/altitude-closure.json"))
    check(re.fullmatch("[0-9a-f]{40}", closed["index_commit"]), "missing closure commit")
    files = {p.name for p in folder.iterdir()}
    check(set(NAMES).issubset(files), "incomplete 1151")
    parts = []
    for name in NAMES:
        check_time()
        path = folder / name
        check(path.stat().st_nlink == 1, "linked evidence")
        parts.append(blob(folder, name))
    if files != set(NAMES):
        check(len(files) == 19, "unknown study material")
        extra, = files - set(NAMES)
        note = blob(folder, extra)
        check(any(extra == "." + name + ".prefix.tmp" and len(note) < len(data) and data.startswith(note)
                  for name, data in zip(NAMES, parts, strict=True)), "unexplained temp file")
    joined = b"".join(parts)
    expected = dict(schema=1, study="1151", program=code.hex(), index_commit=closed["index_commit"],
                    bytes=1596, files=18, sha256=sha256(joined).hexdigest(), index_tag=parts[-1][-32:].hex())
    check(len(joined) == 1596 and old.canonical(expected) == old.canonical(closed),
          "different 1151 closure")
    check(parts[0] == b"A151" + code, "program binding error")
    prior = prerequisites(root)
    last = code
    high, samples = [], []
    for j in range(1, 18):
        key = NAMES[j]
        prefix = b"AutoCurriculum/1151/1\0" + code + key.encode("ascii") + b"\0" + last
        if j <= 7:
            value = prior[j-1]
            head = b"P151" if j == 1 else b""
        elif j == 17:
            value = b"".join(high)
            head = b"I151"
        else:
            value = head = parts[j][:-32]
        last = sha256(prefix + value).digest()
        check(parts[j] == head + last, "broken 1151 chain " + key)
        if 8 <= j < 17:
            samples.extend(unpack(value))
            high.append(last)
    check(len(samples) == 36 and len(high) == 9, "wrong number of comparisons")
    proof = dict(closure=closed, practice=parts[1][-32:].hex(), high=[x.hex() for x in high])
    return samples, proof


def draws(deltas, guard):
    """Reproduce 53-bit uniforms from pairs of raw words, without choices or random()."""
    check(len(deltas) == 36 and all(type(x) is int and -STEP <= x <= STEP for x in deltas),
          "expected exact whole-split totals")
    random = Random(2612281149).getrandbits
    indices = sha256()
    stream = sha256()
    totals = []
    for j in range(64000):
        if j % 256 == 0:
            guard()
        ids = bytearray()
        total = 0
        for _ in range(36):
            bits = ((random(32) >> 5) << 26) | (random(32) >> 6)
            position = (bits * 36) >> 53
            ids.append(position)
            total += deltas[position]
        totals.append(total)
        indices.update(ids)
        stream.update(total.to_bytes(8, "big", signed=True))
    check(indices.hexdigest() == INDEX_HASH, "unexpected split resamples")
    totals.sort()
    tail = len(totals) // 40
    return dict(interval=[totals[tail-1], totals[-tail]], indices=indices.hexdigest(),
                sums=stream.hexdigest(), draws=len(totals), ranks=[tail-1, len(totals)-tail])


def integer(value):
    check(value.denominator == 1, "lost exact arithmetic")
    return int(value)


def calculate(samples, guard):
    check(len(samples) == 36, "no partial estimate")
    rows, deltas = [], []
    for i, record in enumerate(samples):
        check(len(record) == 2, "missing arm")
        scores = []
        for counts in record:
            check(len(counts) == 5 and all(type(n) is int and 0 <= n <= w*20
                                           for n, w in zip(counts, WIDTH, strict=True)), "invalid counts")
            scores.append(sum(Fraction(n, w * 20) for n, w in zip(counts, WIDTH, strict=True)) / 5)
        a, b = scores
        net = integer((a-b) * STEP)
        deltas.append(net)
        rows.append(dict(split="NH%02d" % (i+1), live=integer(a*STEP), peer=integer(b*STEP), delta=net))
    counts = [sum(x > 0 for x in deltas), deltas.count(0), sum(x < 0 for x in deltas)]
    estimate = draws(deltas, guard)
    low, high = estimate["interval"]
    result, reason = "unresolved", "inconclusive"
    if low > 0:
        if counts[0] < 27:
            reason = "mean_only_no_replication"
        else:
            result, reason = "gain", "replicated"
    if high < 0:
        if counts[2] < 27:
            reason = "negative_mean_only"
        else:
            result, reason = "loss", "opposite_direction"
    buckets = []
    for j, width in enumerate(WIDTH):
        a, b = [sum(pair[k][j] for pair in samples) for k in (0, 1)]
        buckets.append(dict(bucket=j+1, live=a, peer=b, delta=a-b, weight=STEP//100//width,
                            denominator=720*width))
    exact = {k: sum(Fraction(row[k], row["denominator"]) for row in buckets)/5
             for k in ("live", "peer", "delta")}
    panel = {k: integer(x*DENOMINATOR) for k, x in exact.items()}
    check(all(panel[key] == sum(r[key] for r in rows) for key in exact), "wrong bucket weights")
    return dict(**panel, denominator=DENOMINATOR, split_denominator=STEP, rows=rows, buckets=buckets,
                signs=counts, bootstrap=estimate, no_variation=min(deltas) == max(deltas),
                decision=result, reason=reason)


def verify(root, timer):
    with timer.batch():
        code, pooled = identify(root, timer)
        samples, proof = receipts(root, code, timer.check)
    with timer.batch():
        result = calculate(samples, timer.check)
        keys = "draw_tv draw_gap step_tv step_gap overlap task_tv".split()
        result.update(matched=True, matched_splits=36, practice=dict(zip(keys, pooled, strict=True)),
                      evidence=proof)
        check(receipts(root, code, timer.check) == (samples, proof), "1151 changed during audit")
    return result


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--minutes", type=float, default=10)
    opts.add_argument("--json", action="store_true", help="emit the independently reconstructed primary summary")
    opts.add_argument("--compare-report", action="store_true", help="also verify the published primary payload")
    args = opts.parse_args()
    start = monotonic()
    timer = Clock(args.minutes, ROOT, start=start, allow_acceptance=True)
    timer.folder = ROOT / "runs/1151"
    with exclusive(ROOT):
        timer.begin()
        result = verify(ROOT, timer)
        if args.compare_report:
            with timer.batch():
                saved = json.loads(blob(ROOT, "report/altitude.json"))["primary"]
                check(old.canonical(saved) == old.canonical(result), "published result mismatch")
        if args.json:
            print(old.canonical(result).decode("utf8"))
        else:
            values = [result[key] for key in ("live", "peer", "delta")] + result["bootstrap"]["interval"]
            print("NH % live, peer | pp gap, lower, upper", *(f"{100*n/DENOMINATOR:.9f}" for n in values))
            print("Split W/T/L", result["signs"], "|", result["decision"], result["reason"])
            print("Primary SHA-256", sha256(old.canonical(result)).hexdigest())
            print("Draw totals SHA-256", result["bootstrap"]["sums"])
            print("Independent arithmetic complete | s", round(monotonic()-start, 3),
                  "| max batch s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
