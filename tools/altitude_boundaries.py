"""Differential first-loss audit with twenty artificial hand-built pairs of policies."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude import independent, scoring
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.altitude.inspection import ObservationSet
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.review import physical, row_code
from autocurriculum.orders.inputs import Policy
from autocurriculum.practice.decode import fuel_key
from autocurriculum.precision.policies import STEPS, pack
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.visited import Visits
from autocurriculum.runtime import exclusive, working_set_peak
from tools.altitude_engine import run_js

PATH = ((24, -4, 10), (20, -4, 9), (15, -5, 9), (10, -5, 8), (6, -4, 6), (3, -3, 4), (1, -2, 2))
MAPPING = fuel_key(scoring.FUEL)


def synthetic(first, second, *, alias=False):
    masks = (first, second, 2, 4, 4, 4, 4)
    seen = set()
    table, values = {}, []
    for s, mask in zip(PATH, masks, strict=True):
        if mask:
            key = s[0], s[1], MAPPING(*s)
            table[key] = mask
            seen.add(s)
            values.append([*key, *(int(bool(1 << a & mask)) for a in range(3))])
    if alias:
        seen.remove(PATH[0])
        seen.add((24, -4, 11))
    text = pack([dict(step=step, q=values if step else []) for step in STEPS])
    visits = Visits(seen, frozenset(table), MAPPING)
    record = dict(table=[[row_code(*key, 0)//8, mask] for key, mask in table.items()],
                  exact=sorted(map(physical, seen)))
    return Policy(MAPPING, table), visits, text, record


def arms():
    launch, alias = synthetic(2, 1), synthetic(6, 1, alias=True)
    later, absent = synthetic(2, 2), synthetic(0, 1)
    pairs = [(launch, alias), (alias, launch), (launch, launch), (alias, alias),
             (later, absent), (absent, alias), (alias, later)]
    return tuple(pairs[i % len(pairs)] for i in range(20))


def run(timer, compare_js=True):
    with timer.batch():
        seeds = tuple(9_000_000_000_000 + j for j in range(20))
        groups = launches(HIGH)
        pairs = arms()
        inputs = tuple((s, (left[2], right[2])) for s, (left, right) in zip(seeds, pairs, strict=True))
        name = "NH01"  # label required for synthetic commitment interoperability
        sample = ObservationSet("high", "NH", tuple(map(len, groups)), Inspector(timer.check))
        sample.begin(name, seeds, groups)
    for i, (seed, pair) in enumerate(zip(seeds, pairs, strict=True)):
        with timer.batch():
            policies = tuple(x[0] for x in pair)
            visits = tuple(x[1] for x in pair)
            sample.student(i, seed, policies, visits, timer.check)
    with timer.batch():
        report = sample.end()
        accounts = sample.ledger.finish(20, report.counts)
        timing = sample.timing.finish(accounts)
        pressure = sample.opportunity.finish(accounts, timing)
        require(pressure["physical_first"]["1"][0] == 38*20, "different first-action physical limit")
        records = sample.cases.finish(accounts)
        require(all(records.values()) and {r["tier"] for r in records.values()} == {0},
                "missing prespecified case tier")
        # The earlier shared failure at height 22 reaches the tail of the
        # height-24 construction under 012 and 021. Its first failing order is 102.
        require(records["live_only"]["paths"][0]["order"] == "021"
                and records["peer_only"]["paths"][0]["order"] == "021"
                and records["live_only"]["peer_mask"] == records["peer_only"]["live_mask"] == 13
                and records["neither"]["start"] == (22, -2, 8)
                and records["neither"]["paths"][0]["order"] == "102"
                and records["neither"]["live_mask"] == records["neither"]["peer_mask"] == 3,
                "incorrect hand case selection")
        print("Synthetic first-loss audit | all five example classes | flights", report.flights,
              "| steps", report.ticks, "| cache", sample.inspector.edge.cache_info(), flush=True)
    with timer.batch():
        proof = independent.evaluate(name, inputs, groups, timer.check)
        require((report.counts, report.digest, report.flights, report.ticks) == proof,
                "different independent flights")
    if compare_js:
        packet = dict(mode="constructed", name=name, groups=dict(high=groups),
                      cases=[[seed, a[3], b[3]] for seed, (a, b) in zip(seeds, pairs, strict=True)])
        actual = run_js(timer, packet)
        answer = actual["result"]["bands"]["high"]
        require(actual["result"]["steps"] == 0 and answer["trace"] == report.digest.hex()
                and answer["flights"] == report.flights and answer["ticks"] == report.ticks
                and tuple(map(tuple, answer["counts"])) == report.counts
                and sha256(bytes.fromhex(answer["boundaries"])).hexdigest() == sample.losses.hexdigest(),
                "different independent first-loss, practice or trajectory digest")
        print("Two Python paths and offline JavaScript agree | child peak B", actual["rss"])
    print("No learned policies used | path commitment", sample.traces.hexdigest(),
          "| boundary commitment", sample.losses.hexdigest())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--no-js", action="store_true")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, allow_acceptance=True)
    with exclusive():
        timer.begin()
        run(timer, not args.no_js)
    print("Seconds", round(monotonic()-start, 3), "| batches", timer.batches,
          "| longest s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
