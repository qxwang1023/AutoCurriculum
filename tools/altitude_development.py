"""Pilot every optional check with one excluded PT01 pair on development tasks only."""

from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.additions import Additions
from autocurriculum.altitude.capacity import ARMS
from autocurriculum.altitude.inspection import DOMAIN, boundary_bytes
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.mass import Accounts
from autocurriculum.altitude.timing import Timing
from autocurriculum.altitude.protocol import Budget, Reader
from autocurriculum.altitude.review import entry, observe, pilot_spec
from autocurriculum.altitude.scoring import (GROUP, ORDERS, PATH_DOMAIN, SEED, all_orders, decode,
                                             successes, update_pair)
from autocurriculum.codec import canonical, fingerprint
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.protocol import Study
from autocurriculum.runtime import exclusive, working_set_peak
from tools.altitude_engine import run_js
from tools.replication_pilot import inputs


def pilot(timer):
    with timer.batch():
        cfg, pair, pools = inputs(Study.open(Reader(timer)))
        name = pair[0]
        spec = pilot_spec()
        require(pair == ("PT01", *spec["seeds"]), "excluded dyad required")
        groups = tuple(tuple(map(tuple, b)) for b in pools["dev"])
        require(sum(map(len, groups)) == 355 and all(1 <= s[0] <= 16 for b in groups for s in b),
                "unexpected development grid")
        inspect = Inspector(timer.check)
        mapping = fuel_key(cfg["arms"]["live"]["fuel"])
        more = Additions(groups, mapping, inspect, timer.check)
        ledger = Accounts(tuple(map(len, groups)))
        timing = Timing(tuple(map(len, groups)))
        more.begin(name, pools["train"], timer.check)
        trace = sha256(PATH_DOMAIN + name.encode("ascii"))
        boundaries = sha256(DOMAIN + b"dev\0" + name.encode("ascii"))
    rows, _, _, visits, signature = observe(cfg, pair, pools["train"], timer)
    frozen = {(r["seed"], r["method"]): r["policy"] for r in rows}
    ticks = flights = 0
    curve = other = 0
    for seed in pair[1:]:
        with timer.batch():
            texts = tuple(frozen[seed, a] for a in ARMS)
            people = tuple(visits[seed, a] for a in ARMS)
            policies = tuple(decode(text, mapping, timer.check) for text in texts)
            start = monotonic()
            more.student(seed, texts, policies, people, timer.check)
            curve += monotonic()-start
            start = monotonic()
            trace.update(SEED.pack(seed))
            for b, group in enumerate(groups):
                trace.update(GROUP.pack(b, len(group)))
                for state in group:
                    trips = tuple(all_orders(p, state) for p in policies)
                    ticks += update_pair(trace, state, trips)
                    flights += 12
                    events = tuple(inspect.observe(t, v, ORDERS) for t, v in zip(trips, people, strict=True))
                    initial = tuple(v.kind(state) for v in people)
                    boundaries.update(boundary_bytes(initial, events))
                    marks = tuple(map(successes, trips))
                    ledger.add(b, marks, initial, events, trips)
                    timing.add(b, marks, events, trips)
                    more.observe(b, state, marks, trips, events)
            other += monotonic()-start
    with timer.batch():
        request = dict(mode="development", name=name, groups=dict(dev=groups), explore="dev",
                       entry=entry(spec, [signature]), profile=cfg["profile"])
        segment = more.end(2)
        tally = ledger.finish(2, ledger.hits)
        orders = {k: {arm: sum(row[1] for j, row in enumerate(x["masks"]) if j & 1 << bit)
                      for arm, x in tally["arms"].items()} for bit, k in enumerate(ORDERS)}
        result = more.finish(dict(accounts=tally, orders=orders, timing=timing.finish(tally)), splits=1)
        expected = dict(trace=trace.hexdigest(), boundaries=boundaries.hexdigest(), counts=ledger.hits,
                        flights=flights, ticks=ticks, exploration=segment)
        print("PT01 | Python engineering steps 160000 | curve flights", flights*21,
              "| independent priority pairs", 4*355*36, "| checked moves", ticks,
              "| interventions", sum(x["attempts"] for x in result["variations"].values()), flush=True)
        print("Curve s", round(curve, 3), "| diagnostic s", round(other, 3),
              "| Python commitment", fingerprint(expected), "| reduced B", len(canonical(result)), flush=True)
    start = monotonic()
    offline = run_js(timer, request)
    require(offline["result"] == dict(name=name, steps=160000, bands=dict(dev=expected)),
            "inconsistent independent learning curve, priority, first-loss or trajectory result")
    print("JS engineering steps 160000 | identical proofs | peak B", offline["rss"],
          "| seconds", round(monotonic()-start, 3), flush=True)


def main():
    start = monotonic()
    timer = Budget(10, start=start, allow_acceptance=True)
    with exclusive():
        timer.begin()
        pilot(timer)
    print("Seconds", round(monotonic()-start, 3), "| batches", timer.batches,
          "| longest s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
