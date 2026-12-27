"""Second implementation, from 030 bytes to full flights without any prefix shortcuts."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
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
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import audited, panels, ready, replayed
from tools.orders_reference import Archive, actions, ensure, frame_proof, loss, play

PRIORITIES = ("012", "021", "102", "120", "201", "210")
RULES = [("both", "012")] + [(k, o) for k in ("empty", "tie", "both") for o in PRIORITIES[1:]]
TABLES = [actions(*r) for r in RULES]
FOCUS = ((14, -4, 8), (15, -4, 8))
NAMES = [f"SC{i:02}" for i in range(1, 17)] + [f"SH{i:02}" for i in range(1, 37)]


def archived(split, arm, seed, assignment, original, student, key, paths, stats, guard):
    """All study arms. Check 355 flags and all observed masks and first errors."""
    bits, launch, failures, tapes, _ = original
    first = {(b, i): m for b, i, m in launch}
    errors = {(b, i): (path, t) for b, i, path, t, *_ in failures}
    local = sha256()
    position = 7100
    for b, bucket in enumerate(assignment):
        for i, origin in enumerate(bucket):
            result = play(origin, student, key, 20, TABLES[0])
            masks, moves, _, end = result
            success = end == "soft"
            ensure(int(success) == int(bits[position]), "012 landing flag")
            ensure(first.get((b, i)) == (None if masks[0] in (1, 2, 4) else masks[0]), "first masks")
            if b == 4:
                ensure(tapes[-1][i] == "".join(map(str, masks)), "B5 masks")
            if not success:
                ensure(errors[b, i] == ("".join(map(str, moves)), loss(origin, moves, end)), "first loss")
            local.update(bytes([len(moves), int(success)]) + masks + moves)
            position += 1
            stats["original"] += 1
            stats["original_hits"] += success
        guard()
    paths.update(canonical([split, arm, seed, local.hexdigest()]))


def all_frames(assignment, original, student, key, stats, guard):
    bits, _, _, tapes, _ = original
    i = 0
    for tick in range(21):
        guard()
        for b, bucket in enumerate(assignment):
            for k, origin in enumerate(bucket):
                masks, moves, _, end = play(origin, student, key, tick, TABLES[0])
                ensure(int(end == "soft") == int(bits[i]), "historical visit")
                if b == 4 and (len(tapes) == 21 or tick == 20):
                    ensure("".join(map(str, masks)) == tapes[tick if len(tapes) == 21 else 0][k],
                           "historical action tape")
                    stats["archived_tapes"] += 1
                stats["launches"] += 1
                stats["steps"] += len(moves)
                i += 1
    ensure(i == len(bits), "wrong flag length")


def point(origin, moves):
    """Position after k actions by summing displacements from the launch."""
    k = len(moves)
    y, v, f = origin
    return (y + k*v + sum((k-i)*(a-1) for i, a in enumerate(moves)),
            v + sum(moves) - k, f - sum(moves))


def full_compare(arm, seed, index, origin, student, key, expected, proofs, stats):
    """Compare every order, including failures with different failure trajectories."""
    base = play(origin, student, key, 20, TABLES[0])
    masks, moves, _, end = base
    strict = all(x in (1, 2, 4) for x in masks)
    proofs[arm, 0].update(bytes((len(moves), int(end == "soft"))) + moves + masks)
    bits = int(end != "soft")
    stats["starts"] += 1
    stats["strict"] += strict
    stats["strict_failures"] += strict and bits
    stats["steps"] += len(moves)
    stats["flights"] += 1
    for j in range(1, len(TABLES)):
        fresh = play(origin, student, key, 20, TABLES[j])
        tags, alt, _, status = fresh
        bits |= (status != "soft") << j
        stats["flights"] += 1
        stats["steps"] += len(alt)
        if strict:
            ensure(base == fresh, "strict control")
            stats["negative_controls"] += 1
        if moves == alt:
            ensure(base == fresh, "same choices led to different flight")
            continue
        pos = next(t for t, pair in enumerate(zip(moves, alt)) if pair[0] != pair[1])
        before = point(origin, moves[:pos])
        trial = play(origin, student, key, 20, TABLES[0], override=(pos+1, alt[pos]))
        row = [index, j, pos+1, list(before), masks[pos], min(before[2], 2), moves[pos], alt[pos],
               loss(origin, moves, end), loss(origin, alt, status), loss(origin, trial[1], trial[3]),
               end, status, trial[3]]
        proofs[arm, 1].update(canonical(row))
        proofs[arm, 1].update(bytes((len(alt),)) + alt + tags)
        stats["divergent"] += 1
        stats["flips"] += (end == "soft") != (status == "soft")
    ensure(bits == expected.get(index, 0), f"mismatch {arm} {seed} {origin}")


def check(timer, archive, split, audit, record, mode, pilot):
    with timer.batch():
        pools = archive.starts(split)
        stress = split.startswith("SC")
        points = FOCUS if stress else tuple(tuple(s) for bucket in pools for s in bucket)
        seeds = archive.cfg["splits"][split]
        selected = ("joint", "live") if stress else ("live", "peer", "clock", "prior", "joint")
        misses = {k: dict(r["misses"]) for k, r in record.items()}
    stats = Counter()
    proofs = defaultdict(sha256)
    reference = Counter()
    all_masks = sha256()
    whole = sha256()
    start = monotonic()
    for pair in range(1 if pilot else len(seeds)//2):
        with timer.batch():
            for arm, seed, rows, original in archive.pair(split, pair):
                key = archive.keys[arm]
                timer.check()
                if mode == "frames":
                    all_frames(pools, original, rows, key, stats, timer.check)
                    continue
                count, signature = frame_proof(rows)
                stats["masks"] += count
                stats["frames"] += 21
                all_masks.update(canonical([split, arm, seed, signature]))
                archived(split, arm, seed, pools, original, rows, key, whole, stats, timer.check)
                if arm not in selected:
                    continue
                for i, origin in enumerate(points):
                    if i % 32 == 0:
                        timer.check()
                    idx = seeds.index(seed) * len(points) + i
                    full_compare(arm, seed, idx, origin, rows, key, misses[arm], proofs, stats)
                    if stress:
                        old = play(origin, rows, key, 20, TABLES[0])
                        if i == 1:
                            once = (1, 1) if old[0][0] == 0 else None
                            local = play(origin, rows, key, 20, TABLES[0], override=once)
                            reference[arm] += int(local[-1] == "soft")
    if not pilot and mode == "full":
        ensure(all_masks.hexdigest() == audit["masks"], "independent full-frame mask digest")
        ensure(whole.hexdigest() == audit["paths"], "original paths digest")
        for arm in selected:
            ensure(proofs[arm, 0].hexdigest() == record[arm]["original"], "original rule identity")
            ensure(proofs[arm, 1].hexdigest() == record[arm]["events"], "changed paths or first loss")
            if stress:
                ensure(reference[arm] == audit["stats"][arm]["control"], "independent local control")
    print("pilot" if pilot else "verified", mode, split, dict(stats),
          "s", round(monotonic()-start, 2), flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("full", "frames"))
    parser.add_argument("--minutes", type=float, default=90)
    parser.add_argument("--first", choices=NAMES, default=NAMES[0])
    parser.add_argument("--last", choices=NAMES, default=NAMES[-1])
    parser.add_argument("--pilot", action="store_true", help="first dyad on SC01 and SH01, no estimates")
    args = parser.parse_args()
    names = NAMES[NAMES.index(args.first):NAMES.index(args.last)+1]
    if args.pilot:
        names = ["SC01", "SH01"]
    if not names:
        parser.error("empty verification range")
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    totals = Counter()
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            audit = audited(timer, sources)
            ready(audit)
            replay = replayed(timer, sources)
            ready(replay)
            raw = {p: Archive(ROOT, p) for p in sources}
        for split in names:
            with timer.batch():
                a, r = audit.read(split), replay.read(split)
            totals.update(check(timer, raw[split[:2]], split, a, r, args.mode, args.pilot))
            if not args.pilot:
                k = NAMES.index(split) + 1
                command = f"python tools/orders_verify.py {args.mode} --first {NAMES[min(k, 51)]}"
                checkpoint(ROOT, command, "1148", "reference " + args.mode + " " + split, k, len(NAMES))
            timer.check()
    print("Coverage", "timing only" if args.pilot else (names[0], names[-1]), dict(totals),
          "elapsed", round(monotonic()-START, 3), "longest batch", round(timer.max_elapsed, 3),
          "peak", working_set_peak(), flush=True)


if __name__ == "__main__":
    main()
