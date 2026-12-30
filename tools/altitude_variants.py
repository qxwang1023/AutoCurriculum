"""Measure one synthetic high split with the optional curve, support and action changes."""

from argparse import ArgumentParser
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.additions import Additions
from autocurriculum.altitude.grid import HIGH, ORIGINAL, launches
from autocurriculum.altitude.inspection import ObservationSet
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.scoring import ORDERS
from autocurriculum.codec import canonical, fingerprint
from autocurriculum.replication.enrollment import require
from autocurriculum.runtime import exclusive, working_set_peak
from tools.altitude_boundaries import MAPPING, arms
from tools.altitude_engine import run_js


def constructed(timer):
    with timer.batch():
        groups = launches(HIGH)
        guard = timer.check
        inspector = Inspector(guard)
        sample = ObservationSet("high", "NH", tuple(map(len, groups)), inspector)
        more = Additions(groups, MAPPING, inspector, guard)
        name = "NH01"  # synthetic roster label only
        seeds = tuple(9_000_000_000_000 + j for j in range(20))
        sample.begin(name, seeds, groups)
        more.begin(name, launches(ORIGINAL), guard)
        pairs = arms()
    curves = readings = 0
    for i, (seed, pair) in enumerate(zip(seeds, pairs, strict=True)):
        with timer.batch():
            policies, views, codes = (tuple(x[j] for x in pair) for j in range(3))
            start = monotonic()
            more.student(seed, codes, policies, views, guard)
            now = monotonic()
            curves += now-start
            sample.student(i, seed, policies, views, guard, hook=more.observe)
            readings += monotonic()-now
    with timer.batch():
        exploratory = more.end()
        endpoint = sample.end()
        tally = sample.ledger.finish(len(seeds), endpoint.counts)
        orders = {k: {arm: sum(q[1] for j, q in enumerate(x["masks"]) if j & 1 << bit)
                      for arm, x in tally["arms"].items()} for bit, k in enumerate(ORDERS)}
        result = more.finish(dict(accounts=tally, orders=orders, timing=sample.timing.finish(tally)), splits=1)
        require(all(x["flights"]*2 == endpoint.flights*21 for x in result["curves"].values())
                and all(x["attempts"] > x["resumed"] > 0 for x in result["variations"].values()),
                "incomplete counterfactual fixture")
        print("Synthetic only | high flights", endpoint.flights, "| ticks", endpoint.ticks,
              "| curve flights", endpoint.flights*21, "| fixed pairs", 36*20*2*394)
        for arm in ("live", "peer"):
            v = result["variations"][arm]
            q = result["support"]["arms"][arm]["total"]
            require(q["forced_empty"] > 0 and q["forced_by_support"] == 0, "support example failed")
            print(arm, "| replacements", v["attempts"], "| nonterminal continuations", v["resumed"],
                  "| fixed and adaptive checks", v["sha256"])
        print("Curves s", round(curves, 3), "| other flight checks s", round(readings, 3),
              "| reduced bytes in memory", len(canonical(result)), "| proof", fingerprint(result))
        packet = dict(mode="constructed", name=name, groups=dict(high=groups), explore="high",
                      cases=[[seed, a[3], b[3]] for seed, (a, b) in zip(seeds, pairs, strict=True)])
    started = monotonic()
    js = run_js(timer, packet)
    require(js["result"]["bands"]["high"] == dict(**sample.last_proofs, exploration=exploratory),
            "offline replay mismatch in paths, coverage, curve, variants or first-loss intervention")
    print("Offline engine verification s", round(monotonic()-started, 3), "| peak B", js["rss"],
          "| matching digest", fingerprint(exploratory))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive():
        timer.begin()
        constructed(timer)
    print("Seconds", round(monotonic()-start, 3), "| batches", timer.batches,
          "| longest s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
