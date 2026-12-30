"""Exercise every launch control against Python using artificial policies and old role lists."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.cases import paired
from autocurriculum.altitude.duration import distances
from autocurriculum.altitude.grid import ORIGINAL, candidates
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.panels import ROSTERS
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.scoring import ORDERS
from autocurriculum.codec import canonical, read_json
from autocurriculum.pools import minimum_fuel
from autocurriculum.replication.enrollment import materialize, require
from autocurriculum.runtime import exclusive, working_set_peak
from tools.altitude_boundaries import arms
from tools.altitude_engine import run_js


def memberships(timer):
    data, digest, count = {}, sha256(), 0
    with timer.batch():
        files = ("configs/replication-roster.json", "runs/1100/manifest.json")
        panels = [read_json(ROOT / path)["splits"] for path in files]
        domain = tuple(candidates(ORIGINAL))
    for population, source in zip(ROSTERS.values(), panels, strict=True):
        for split in population:
            with timer.batch():
                spec = source[split]
                data[split] = dict(seed=spec["seed"], sealed=spec["files"]["sealed"])
                held = {tuple(p) for bucket in materialize(spec, "sealed") for p in bucket}
                require(len(held) == 355, "different ordinary inventory")
                record = bytes(2 if p in held else int(minimum_fuel(*p[:2]) <= p[2]) for p in domain)
                digest.update(record)
                count += record.count(2)
    require(count == 72*355 and len(data) == 72, "different number of role assignments")
    return data, count, digest.hexdigest()


def physics(timer, graph):
    """Byte comparisons with an exact-state reverse search and an unlimited-duration graph."""
    record, count = sha256(), 0
    for h in range(1, 41):
        with timer.batch():
            data = bytearray()
            for v in range(-32, 32):
                timer.check()
                length = distances().get((h, v))
                for left in range(1, 25):
                    need = length-v-1 if length and length <= left else 255
                    data.append(need)
                    for f in range(25):
                        data.append(graph.mask((h,v,f), left))
                        count += 1
            record.update(data)
    return count, record.hexdigest()


def manual(timer, pairs, checker):
    digest = sha256()
    count = trials = 0
    for h in range(1, 25):
        with timer.batch():
            for v in range(-4, 2):
                timer.check()
                for f in range(25):
                    for j, order in enumerate(ORDERS):
                        pair = pairs[(h*7+v+f+j) % len(pairs)]
                        obs = paired((h,v,f), order, tuple(m[0] for m in pair), tuple(m[1] for m in pair),
                                     checker, replacements=True)
                        digest.update(canonical(obs) + b"\n")
                        count += 1
                        trials += sum(len(obs[k]["replacements"]) for k in ("live", "peer"))
    return count, trials, digest.hexdigest()


def run(timer):
    roles, slots, membership = memberships(timer)
    print("Verified old role memberships in Python", slots, "| exercise steps 0", flush=True)
    with timer.batch():
        check = Inspector(timer.check)
        pairs = arms()[:7]
        figures = [[m[3] for m in arm] for arm in pairs]
    queries, universe = physics(timer, check.graph)
    print("Physical queries", queries, "| full addressable space including impossible states", flush=True)
    launches, trials, trajectories = manual(timer, pairs, check)
    print("Artificial controls", launches, "| different thrusts", trials, flush=True)
    case = dict(mode="interface", cohorts=roles, fixtures=figures)
    expected = dict(requests=queries, exposed=slots, launches=launches, trials=trials,
                    membership=membership, universe=universe, manual=trajectories)
    actual = run_js(timer, case)
    require(actual["result"] == expected, "different interactive reconstruction " + str((actual,expected)))
    print("All UI state checks passed", actual)


def main():
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    started = monotonic()
    timer = Budget(args.minutes, start=started, allow_acceptance=True)
    with exclusive():
        timer.begin()
        run(timer)
    print("Wall s", round(monotonic()-started, 3), "| batches", timer.batches,
          "| max batch s", round(timer.max_elapsed, 3), "| parent peak B", working_set_peak())


if __name__ == "__main__":
    main()
