"""Independent forward probability flow for the frozen-policy uniform-step check."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import lcm
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, uniform_series
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_reference import Archive, ensure

NAMES = [f"SC{i:02}" for i in range(1, 17)] + [f"SH{i:02}" for i in range(1, 37)]
FOCUS = ((14, -4, 8), (15, -4, 8))
UNIT = 6**24


def forward(start, lookup, guard, horizon=24):
    """Distribute probability by depth. Propagate fractions only on actual branches."""
    shares = {start: 1}
    hits = terminal = nodes = 0
    for tick in range(1, horizon+1):
        layer = {}
        for (h, v, f), probability in shares.items():
            nodes += 1
            if nodes % 1024 == 0:
                guard()
            mask = lookup(h, v, f)
            ensure(0 <= mask < 2**(min(2, f)+1), "forbidden move")
            if mask and mask in (1, 2, 4):
                actions = (mask.bit_length()-1,)
            else:
                actions = tuple(a for a in range(min(2, f)+1) if not mask or mask & (1 << a))
            part = probability if len(actions) == 1 else Fraction(probability, len(actions))
            for a in actions:
                y = h + v + a - 1
                speed = v + a - 1
                if y <= 0 or y > 40 or tick == horizon:
                    terminal += part
                    if y <= 0 and speed >= -1:
                        hits += part
                else:
                    point = (y, speed, f-a)
                    layer[point] = layer.get(point, 0) + part
        shares = layer
        if not shares:
            break
    ensure(not shares and terminal == 1, "terminal probability incomplete")
    return hits, nodes


def verify(timer, archive, split, original, pilot):
    stress = split.startswith("SC")
    with timer.batch():
        pools = archive.starts(split)
        starts = [(None, s) for s in FOCUS] if stress else [
            (len(pool), tuple(s)) for pool in pools for s in pool]
        common = lcm(*(len(pool) for pool in pools))
        selected = ("live", "joint") if stress else ("live", "peer", "clock", "prior", "joint")
        members = archive.cfg["splits"][split]
    count = Counter()
    total = {a: [0] * (4 if stress else 1) for a in selected}
    identity = sha256()
    for group in range(1 if pilot else len(members)//2):
        with timer.batch():
            for arm, seed, rows, _ in archive.pair(split, group):
                if arm not in selected:
                    continue
                key = archive.keys[arm]

                def lookup(h, v, f):
                    index = key(h, v, f)
                    return rows[index][-1] if index in rows else 0

                seq = sha256()
                firm = True
                wins = []
                for i, (width, start) in enumerate(starts):
                    if i % 128 == 0:
                        timer.check()
                    success, nodes = forward(start, lookup, timer.check)
                    numeral = success * UNIT
                    ensure(numeral == int(numeral), "unrepresentable probability")
                    value = int(numeral)
                    seq.update(value.to_bytes(8, "big"))
                    count["launches"] += 1
                    count["nodes"] += nodes
                    count["mixed"] += int(0 < value < UNIT)
                    if stress:
                        firm &= lookup(*start) in (1, 2, 4)
                        wins.append(value)
                        total[arm][i] += value * UNIT
                    else:
                        total[arm][0] += value * (common//width)
                if stress:
                    total[arm][2] += wins[0] * wins[1]
                    total[arm][3] += wins[0] * wins[1] * firm
                identity.update(canonical([split, arm, seed, seq.hexdigest()]))
    if not pilot:
        ensure(identity.hexdigest() == original["digest"], "per-launch probabilities")
        for arm in selected:
            ensure(total[arm] == original["arms"][arm]["scores"], "aggregated probability")
    print("pilot" if pilot else "verified", split, dict(count), flush=True)
    return count


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=60)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--first", choices=NAMES, default=NAMES[0])
    p.add_argument("--last", choices=NAMES, default=NAMES[-1])
    args = p.parse_args()
    names = NAMES[NAMES.index(args.first):NAMES.index(args.last)+1]
    if args.pilot:
        names = ["SC01", "SH01"]
    if not names:
        p.error("empty verification range")
    total = Counter()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            if not args.pilot:
                series = uniform_series(timer, sources)
                ready(series)
            archives = {k: Archive(ROOT, k) for k in sources}
        for name in names:
            with timer.batch():
                record = None if args.pilot else series.read(name)
            total.update(verify(timer, archives[name[:2]], name, record, args.pilot))
            if not args.pilot:
                j = NAMES.index(name)+1
                cmd = f"python tools/orders_uniform_verify.py --first {NAMES[min(j, 51)]}"
                checkpoint(ROOT, cmd, "1148", "forward " + name, j, len(NAMES))
            timer.check()
    print("Forward", names[0], names[-1], dict(total), "longest", round(timer.max_elapsed, 2),
          "elapsed", round(monotonic()-START, 2), "peak", working_set_peak())


if __name__ == "__main__":
    main()
