"""Compare every addressable practice-prefix query with the browser implementation on PT01."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.cases import prefix, verified_pair
from autocurriculum.altitude.protocol import Budget, Reader
from autocurriculum.altitude.review import entry, pilot_spec
from autocurriculum.altitude.scoring import FUEL
from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.practice.decode import fuel_key
from autocurriculum.precision.policies import STEPS
from autocurriculum.replication.enrollment import ARMS, require
from autocurriculum.replication.protocol import Study
from autocurriculum.runtime import exclusive, working_set_peak
from tools.altitude_engine import EXPOSURE, run_js

# Development-only exercise digest from tools/altitude_engine.py. No evaluation panel is read here.
PILOT = "f6bac484763beaefe091e8e77db337a0cbcdb72faaf5fe93d0d242ffc186d547"


def queries(timer, frame, visits, digest, total):
    """Read masks, fuel group and exposure. No launches are scored here."""
    count = 0
    for h in range(1, 41):
        timer.check()
        fields = bytearray()
        for v in range(-32, 32):
            for f in range(25):
                state = h, v, f
                mask = frame.mask(state)
                kind = EXPOSURE.index(visits.kind(state))
                require((kind == 0) == (mask == 0), "unexplained checkpoint exposure")
                total[kind] += 1
                count += kind == 2
                fields.append(frame.key(*state)*32 + kind*8 + mask)
        digest.update(fields)
    require(count == len(visits.states), "not every observed state was counted")
    return count


def audit(timer):
    with timer.batch():
        old = Study.open(Reader(timer))
        plan = old.plan["sample"]["pilot"]
        spec = pilot_spec()
        require(plan["eligible"] is False and plan["seeds"] == spec["seeds"]
                and plan["split"] == spec["seed"], "unknown engineering sample")
        expected = entry(spec, [PILOT])
        mapping = fuel_key(FUEL)
    texts, raw, tasks, visits, signature = verified_pair(timer, old.original, spec, "PT01", 1, expected)
    require(signature == PILOT, "different PT01 signature")
    total, seen = [0, 0, 0], []
    digest = sha256()
    cutoffs = 0
    for arm in ARMS:
        for student in spec["seeds"]:
            key = student, arm
            with timer.batch():
                frames = checked_frames(texts[key], timer.check)
                ends = set()
                n = 0
                for _, _, actions, _ in raw[key]["records"]:
                    n += len(actions)
                    ends.add(n)
                require(n == 40000, "incomplete practice")
                cutoffs += len(set(STEPS[1:-1]) - ends)
            previous = set()
            for step, table in zip(STEPS, frames, strict=True):
                with timer.batch():
                    policy = Policy(mapping, table)
                    view = prefix(raw[key], tasks, policy, step, timer.check)
                    require(previous <= view.states <= visits[key].states, "incorrect chronology")
                    previous = view.states
                    seen.append(queries(timer, policy, view, digest, total))
            require(previous == visits[key].states, "different final exposure")
    require(cutoffs and sum(total) == 40 * 64 * 25 * 21 * 4 and min(total), "insufficient test coverage")
    print("PT01 prefix queries", sum(total), "| checkpoints inside an episode", cutoffs,
          "| absent, alias, exact", total, flush=True)
    check = run_js(timer, dict(mode="prefix", name="PT01", entry=expected, profile=old.original["profile"]))
    require(check["result"] == dict(steps=160000, seen=seen, total=total, sha256=digest.hexdigest()),
            "different offline exposure or policy")
    print("Equal across Python and JS", digest.hexdigest(), "| engineering steps per engine 160000",
          "| JS peak B", check["rss"])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, allow_acceptance=True)
    with exclusive():
        timer.begin()
        audit(timer)
        print("Wall s", round(monotonic()-start, 3), "| batches", timer.batches,
              "| max s", round(timer.max_elapsed, 3), "| parent peak B", working_set_peak())


if __name__ == "__main__":
    main()
