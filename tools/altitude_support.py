"""Check the analytical fuel ceiling, forward occupancy and a predecessor reconstruction."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.grid import HIGH, ORIGINAL, candidates, launches
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.scoring import FUEL
from autocurriculum.altitude.support import expand
from autocurriculum.altitude.support_check import bound_table, previous, support
from autocurriculum.codec import fingerprint, read_json
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import materialize, require
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.world import step


def witness(h, v, f, ordinary):
    """Reach a ceiling from a feasible launch without using the future high-altitude strategy."""
    burn = 24-f
    t = burn+1-v
    seq = [2]*(burn//2) + [1]*(burn%2)
    require(len(seq) <= t < 24, "no front-loaded certificate")
    seq.extend([0]*(t-len(seq)))
    initial = h - t + t*(t+1)//2 - sum((t-i)*a for i, a in enumerate(seq))
    origin = (initial, 1, 24)
    require(origin in ordinary, "certificate has no feasible source")
    state = origin
    for i, a in enumerate(seq):
        state, _, end = step(state, a, 24-i)
        require(not end, "certificate touched a terminal state")
    require(state == (h, v, f), "ceiling is not attained")
    return dict(start=origin, thrusts="".join(map(str, seq)))


def universe(timer):
    """Two optimistic practice inventories. Neither uses a training draw or a learned policy."""
    with timer.batch():
        groups = launches(HIGH)
        inputs = [[list(candidates(ORIGINAL))], launches(ORIGINAL)]
        known, frequencies = previous(inputs, timer.check)
        require(all(mask in (1, 3) for mask in known.values()), "non-nested practice inventories")
        ordinary = {s for group in inputs[1] for s in group}
        results = []
    for i, practice in enumerate(inputs):
        with timer.batch():
            points, keys = support(known, 1 << i)
            forward = expand(practice, fuel_key(FUEL), timer.check)
            domain = forward.potential
            require(points == domain.states and keys == domain.rows
                    and frequencies[i] == list(forward.widths), "forward and inverse supports differ")
            table = bound_table(groups, known, 1 << i)
            for row in table["ceiling"]:
                require(row["upper"] == row["attained"], "loose fuel ceiling")
                row["certificate"] = witness(row["height"], row["velocity"], row["upper"], ordinary)
            counts = Counter(domain.kind(s) for group in groups for s in group)
            require(sum(counts.values()) == 394 and counts["exact"] <= 394-table["excluded"],
                    "physical practice exposure exceeds bound")
            results.append(dict(starts=sum(map(len, practice)), states=len(points), rows=len(keys),
                                exposure=dict(counts), bound=table))
            print("Possible practice launch set", results[-1]["starts"], "| states", len(points),
                  "| keys", len(keys), "| potential high", dict(counts), flush=True)
            print("Above analytical ceiling", table["by_bucket"], "| sum", table["excluded"],
                  "| tight cells", sum(r["upper"] == r["attained"] for r in table["ceiling"]), "/ 24")
    return results


def audit(timer, panel, records):
    """Prove exact coverage of potential practice states before using any forced-prefix counts."""
    with timer.batch():
        names = tuple(panel)
        require(len(names) == 36 and set(names) == records.keys(), "missing split assignment")
        practice = [materialize(panel[name], "train") for name in names]
        known, widths = previous(practice, timer.check)
        groups = launches(HIGH)
        caps = bound_table(groups, known, (1 << len(names))-1)
    for i, name in enumerate(names):
        with timer.batch():
            points, keys = support(known, 1 << i)
            row = records[name]
            require(row["states"] == len(points) and row["rows"] == len(keys)
                    and row["first_depth"] == widths[i]
                    and row["state_hash"] == fingerprint(sorted(points))
                    and row["row_hash"] == fingerprint(sorted(keys)),
                    "inverse support mismatch " + name)
    return caps


def published_panels(timer):
    from autocurriculum.altitude.estimation import published
    from autocurriculum.altitude.evidence import Store
    from autocurriculum.altitude.protocol import Program

    with timer.batch():
        store = Store(Program.open(timer))
        published(store)
        report = read_json(ROOT / "report/altitude.json")["panels"]
        prior = read_json(ROOT / "runs/1100/manifest.json")["splits"]
        old = {k: v for k, v in sorted(prior.items()) if k.startswith("SH")}
    for cohort, panel in (("NH", store.program.previous.study.panel), ("SH", old)):
        data = report[cohort]["exploration"]["support"]
        bound = audit(timer, panel, data["splits"])
        require(bound == data["bound"], "incorrect bound for panel")
        print(cohort, "all source sets and depths verified independently")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--published", action="store_true")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive():
        timer.begin()
        results = universe(timer)
        for h in range(21, 25):
            values = [row["upper"] for row in results[0]["bound"]["ceiling"] if row["height"] == h]
            print("Height", h, "| max fuel for speed -4 to 1", values)
        print("Example (24, -4, 17)", results[1]["bound"]["ceiling"][18]["certificate"])
        if args.published:
            published_panels(timer)
    print("Seconds", round(monotonic()-start, 3), "| batches", timer.batches,
          "| longest s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
