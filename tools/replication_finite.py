"""Finite controls for integer physics, order masks and all 2^21 binary histories."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.feedback.learner import classifier
from autocurriculum.orders.flight import SCOPES, TABLES
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.choices import admissible
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.patterns import EVENTS, N, history, positions
from autocurriculum.replication.protocol import Budget, Study
from autocurriculum.retention.flight import six
from autocurriculum.retention.timeline import timeline
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from autocurriculum.world import step
from tools.replication_paths import LABELS, LANES, action, advance, lookup


def dynamics(study):
    timer = study.timer
    spec = study.original["arms"]["live"]["fuel"]
    primary = classifier(spec)
    frozen = fuel_key(spec)
    transitions = lookups = 0
    for height in range(1, 41):
        with timer.batch():
            for velocity in range(-32, 32):
                if velocity % 8 == 0:
                    timer.check()
                # Encode the group index as a sentinel, for addressing checks only.
                markers = {(height*64+velocity+32)*8+k: bytes([k+1])*21 for k in range(6)}
                for fuel in range(25):
                    state = height, velocity, fuel
                    require(primary(*state) == frozen(*state) == lookup(markers, state, 20)-1,
                            "different 089 key")
                    lookups += 1
                    for thrust in range(min(fuel+1, 3)):
                        for left in range(1, 25):
                            observation = step(state, thrust, left)
                            expected, label = advance(state, thrust, left)
                            reward = 0 if label is None else 1 if label == 0 else -1
                            require(observation.state == expected and observation.reward == reward
                                    and observation.outcome == ("" if label is None else LABELS[label]),
                                    "transition disagreement")
                            transitions += 1
    require(lookups == 64000 and transitions == 4423680, "incomplete domain")
    print("Checked", lookups, "089 state lookups and", transitions, "legal state/action/tick tuples.")


def masks(timer):
    examined = 0
    with timer.batch():
        for f in range(25):
            for mask in range(2 << min(f, 2)):
                allowed = admissible(mask, f)
                for scope, order in LANES:
                    move = action(scope, order, min(f, 2), mask)
                    require(move in allowed and move == TABLES[scope, order][min(f, 2)][mask],
                            "priority disagreement")
                    examined += 1
        require(examined == (2+4+23*8)*16, "missing priority check")
    for base in range(0, 65536, 4096):
        with timer.batch():
            for word in range(base, base+4096):
                for q, scope in enumerate(SCOPES):
                    take = [0, *range(1+5*q, 6+5*q)]
                    packed = sum((word >> bit & 1) * 2**j for j, bit in enumerate(take))
                    require(six(word, scope) == packed, "mask projection disagreement")
    print("Checked", examined, "legal fuel/mask/rule inputs and 65,536 words in all three scopes.")


def histories(timer):
    digest = sha256()
    totals = [0]*len(EVENTS)
    for base in range(0, 1 << N, 8192):
        with timer.batch():
            for word in range(base, base+8192):
                if word % 1024 == 0:
                    timer.check()
                bits = tuple((word >> t) & 1 for t in range(N))
                expected = timeline(bits)
                x = history(word)
                j = sum(a+b for a, b in zip(bits, bits[1:]))
                s = sum(a+b for a, b in zip(expected.retained, expected.retained[1:]))
                first = N if expected.first is None else expected.first
                durable = N if expected.durable is None else expected.durable
                no_recovery = bool(expected.losses) and not expected.recoveries
                late_failure = bool(expected.recoveries) and not bits[-1]
                actual = (*expected.events, first == N, not bits[-1], no_recovery, late_failure)
                require((first, durable) == (x.first, x.durable) and (j, s) == (x.area_j, x.area_s)
                        and expected.losses == tuple(positions(x.losses))
                        and expected.recoveries == tuple(positions(x.recoveries))
                        and actual == x.events and x.suffix == (2**N - 2**durable),
                        "history disagreement at " + str(word))
                digest.update(bytes((first, durable, j, s, *actual)))
                for i, bit in enumerate(actual):
                    totals[i] += bit
        if (base+8192) % (1 << 19) == 0:
            print("Histories verified", base+8192, "peak bytes", working_set_peak(), flush=True)
    require(totals[0] == (1 << N)-1 and totals[4] == 1 and totals[5] == 1 << (N-1)
            and totals[5] == sum(totals[6:])+totals[4], "incomplete histories")
    print("All binary histories.", dict(zip(EVENTS, totals, strict=True)), digest.hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=20)
    p.add_argument("--part", choices=("all", "physics", "masks", "histories"), default="all")
    args = p.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            study = Study.open(timer)
        if args.part in ("all", "physics"):
            dynamics(study)
        if args.part in ("all", "masks"):
            masks(timer)
        if args.part in ("all", "histories"):
            histories(timer)
    print("Elapsed", round(monotonic()-start, 3), "s, batches", timer.batches,
          "max", round(timer.max_elapsed, 3), "s, peak bytes", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(75)
