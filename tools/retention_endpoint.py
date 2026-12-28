"""Recover the primary endpoint directly from 031. No import of the 1149 estimator.

The old miss ledger has the failures of every order at the final frame. Rebuild
the intersections independently, then check the new counts and integrate the
durable-onset distribution with exact fractions.
"""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import lcm
import os
from pathlib import Path
from random import Random
import sys
from time import monotonic
import zlib

START = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure

WIDTHS = (107, 89, 71, 53, 35)
SH = [f"SH{n:02}" for n in range(1, 37)]
SC = [f"SC{n:02}" for n in range(1, 17)]
ARMS = ("live", "peer", "clock")
SIZE = 100 * lcm(*WIDTHS)
DEN = 36 * SIZE
ASSIGNMENTS = ((0, 11, 12, 13, 14, 15), (0, 1, 2, 3, 4, 5), (0, 6, 7, 8, 9, 10))
BITSETS = tuple(sum(1 << i for i in order) for order in ASSIGNMENTS)
PRIOR = "9345af2fe16b8030b2cd2c21b6b93b947557ba063a2756e3bb081dcec82087c5"


def signed(path, expected):
    body = path.read_bytes()
    ensure(sha256(body).hexdigest() == expected, str(path.name))
    return body


def document(path):
    return json.loads(path.read_bytes())


def digest(obj):
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(text.encode("utf-8")).hexdigest()


def wdl(nums):
    return [sum(x > 0 for x in nums), nums.count(0), sum(x < 0 for x in nums)]


def units(values):
    rate = sum(Fraction(n, 100*width) for n, width in zip(values, WIDTHS, strict=True))
    exact = rate * SIZE
    ensure(exact.denominator == 1, "lost rational precision")
    return int(exact)


class Ledger:
    def __init__(self, root):
        self.root = root
        self.folder = root/"runs/1149"
        self.old = json.loads(signed(root/"versions/031/manifest.json", PRIOR))
        self.definition = document(self.folder/"manifest.json")
        self.index = document(self.folder/"index.json")
        ensure(digest(self.definition) == self.index["binding"], "registration mismatch")
        ensure(self.definition["keys"] == SH+SC and set(self.index["files"]) == set(SH+SC)
               and self.index["parts"] == 52, "partial enrollment")
        ensure(digest(self.index["files"]) == self.index["counts"], "changed file inventory")
        for path, expected in self.definition["documents"].items():
            signed(root/path, expected)

    def original(self, split):
        path = "runs/1148/replay/" + split + ".bin"
        header, compressed = signed(self.root/path, self.old["records"][path]).split(b"\n", 1)
        metadata = json.loads(header)
        body = zlib.decompress(compressed)
        ensure(metadata["split"] == split and sha256(body).hexdigest() == metadata["sha"],
               "prior outcomes")
        return json.loads(body)

    def block(self, split):
        data = signed(self.folder/(split+".bin"), self.index["files"][split])
        ensure(len(data) == (2404 if split in SH else 356)
               and data[:8] == b"R149"+split.encode("ascii")
               and data[8:40].hex() == self.index["binding"]
               and sha256(data[:-32]).digest() == data[-32:], "invalid split " + split)
        return data[40:72], data[72:-32]


def sparse_031(arms, names, size):
    """Absence from the complete sparse failure list means success in every lane."""
    loss = []
    for arm in names:
        entry = arms[arm]
        ensure(entry["checks"]["flights"] == size, "031 launch population")
        dense = [0] * size
        for i, mask in entry["misses"]:
            ensure(type(i) is int and type(mask) is int and 0 <= i < size and 0 < mask < 65536
                   and not dense[i], "031 duplicate or invalid miss")
            dense[i] = mask
        loss.append(dense)
    return loss


def final_counts(original):
    loss = sparse_031(original, ARMS, 7100)
    per_bucket, isolated = [], []
    for width, start in zip(WIDTHS, (0, 107, 196, 267, 320), strict=True):
        rows = [[m[i] for m in loss] for i in
                (355*s + x for s in range(20) for x in range(start, start+width))]
        common, empty, tie = BITSETS
        columns = []
        for a, b, c in rows:
            # Coupling the failures by union gives the paired overlap of successes.
            columns.append(tuple(int(mask & common == 0) for mask in (a, b, c, a|b, a|c)))
        per_bucket.append([sum(col) for col in zip(*columns, strict=True)])
        isolated.append([sum(row[arm] & flag == 0 for row in rows)
                         for arm in (0, 1) for flag in (empty, tie)])
    return per_bucket, isolated


def cells(body):
    return [int.from_bytes(body[j:j+2], "big") for j in range(0, len(body), 2)]


def sh_check(old, body):
    final, isolated = final_counts(old)
    values = cells(body)
    ensure(len(values) == 1150, "SH shape")
    end_values, integrated = [], []
    for b in range(5):
        offset = 1000 + 10*b
        current = values[offset:offset+10]
        ensure([current[k] for k in (0,1,2,6,8)] == final[b]
               and [current[k] for k in (3,4,5,7,9)] == final[b], "same-position endpoint")
        offset = 1130 + 2*b
        single = values[offset:offset+2] + values[offset+10:offset+12]
        ensure(single == isolated[b], "empty-only or tie-only mismatch")
        end_values.append(final[b][0] - final[b][1])
        areas = []
        for field in (3, 4):
            series = [values[50*t+10*b+field] for t in range(21)]
            ensure(series == sorted(series) and series[-1] <= WIDTHS[b]*20, "suffix monotonicity")
            # A durable onset at t>0 earns the last half-interval and all subsequent intervals.
            first = [series[0]] + [y-x for x, y in zip(series, series[1:])]
            areas.append(first[0]*40 + sum((41-2*t)*first[t] for t in range(1,21)))
        integrated.append(areas[0]-areas[1])
    columns = [units(col) for col in zip(*final, strict=True)]
    return units(end_values), units(integrated), columns


def sc_check(old, body):
    misses = sparse_031(old, ("live", "joint"), 12)
    last = []
    for items in misses:
        left = {k for k in range(6) if items[2*k] & BITSETS[0] == 0}
        right = {k for k in range(6) if items[2*k+1] & BITSETS[0] == 0}
        last.extend((len(left), len(right), len(left & right)))
    ensure(bytes(last+last) == body[-12:], "stress endpoint")
    return last


def resample(delta, integral, guard):
    """Use uniform variates and multiplicities instead of Random.choices."""
    rng = Random(2612281149)
    indices, vectors = sha256(), sha256()
    columns = ([], [])
    for j in range(64000):
        if not j % 512:
            guard()
        order = bytes(int(36*rng.random()) for _ in range(36))
        indices.update(order)
        counts = Counter(order)
        for dest, src in zip(columns, (delta, integral), strict=True):
            value = sum(src[k] * n for k, n in counts.items())
            dest.append(value)
            vectors.update(value.to_bytes(8, "big", signed=True))
    for col in columns:
        col.sort()
    return dict(indices=indices.hexdigest(), vectors=vectors.hexdigest(),
                endpoint=[columns[0][1599], columns[0][62400]], area_S=[columns[1][1599], columns[1][62400]])


def analyze(timer, ledger):
    slopes, gaps, counts, sc, proofs = [], [], [], [], {}
    for name in SH+SC:
        with timer.batch():
            old = ledger.original(name)
            proof, data = ledger.block(name)
            proofs[name] = proof.hex()
            if name in SH:
                gap, area, totals = sh_check(old, data)
                gaps.append(gap)
                slopes.append(area)
                counts.append(totals)
            else:
                sc.append(sc_check(old, data))
    with timer.batch():
        ensure(digest(proofs) == ledger.index["masks"], "wrong policy stream list")
        out = resample(gaps, slopes, timer.check)
        a, b, c, ab, ac = map(sum, zip(*counts, strict=True))
        ensure(a-b == sum(gaps), "independent net gap")
        out.update(a=a, b=b, clock=c, common=ab, fixed_common=ac,
                   gap=gaps, area=slopes, pressure=list(map(sum, zip(*sc, strict=True))))
        return out


def compare(observed, expected):
    for label in ("indices", "vectors", "endpoint", "area_S"):
        ensure(observed[label] == expected["bootstrap"][label], label)
    ensure(observed["gap"] == expected["primary"]["split"]
           and observed["area"] == expected["areas"]["S"]["split"], "split sums")
    ensure(wdl(observed["gap"]) == expected["primary"]["signs"]
           and wdl(observed["area"]) == expected["areas"]["S"]["signs"], "split signs")
    ensure(expected["primary"]["denominator"] == DEN
           and expected["areas"]["S"]["denominator"] == 40*DEN, "analysis denominator")
    for key in ("a", "b"):
        ensure(observed[key] == expected["primary"][key], "arm totals")
    ensure(observed["common"] == expected["primary"]["both"]
           and observed["clock"] == expected["curves"][-1]["clock_J"]["b"]
           and observed["fixed_common"] == expected["curves"][-1]["clock_J"]["both"],
           "overlaps and control")
    row = expected["sc"]["curves"][-1]
    ensure(observed["pressure"] == [row[a+"_"+s] for a in ("live", "joint")
                                     for s in ("14", "15", "both")], "pressure subjects")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=10)
    p.add_argument("--report", action="store_true", help="also check the distributed JSON")
    args = p.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive():
        timer.begin()
        with timer.batch():
            ledger = Ledger(ROOT)
        out = analyze(timer, ledger)
        for name, key, den in (("gap", "endpoint", DEN), ("area", "area_S", DEN*40)):
            print(name, "pp", f"{100*sum(out[name])/den:+.9f}", "ranks pp",
                  [f"{100*x/den:+.9f}" for x in out[key]], "W/T/L", wdl(out[name]))
        print("SC 089 and 1104, h14, h15, both", out["pressure"])
        print("Draw indices", out["indices"], "paired sums", out["vectors"])
        if args.report:
            with timer.batch():
                compare(out, document(ROOT/"report/retention.json")["summary"])
                print("Independent export check passed")
    print("Old endpoint masks, 52 splits and independent arithmetic passed",
          "elapsed", round(monotonic()-START, 3), "longest", round(timer.max_elapsed, 3),
          "peak", working_set_peak())


if __name__ == "__main__":
    main()
