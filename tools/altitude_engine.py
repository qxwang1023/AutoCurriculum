"""Check the offline reconstruction on PT01. No browser, network or published grades needed."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.protocol import Budget, Reader
from autocurriculum.altitude.review import entry, observe, pilot_spec, trainer_source
from autocurriculum.altitude.scoring import ORDERS, all_orders, decode
from autocurriculum.codec import canonical
from autocurriculum.pools import INF, minimum_fuel
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.protocol import Study
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools.replication_node import command, environment
from tools.replication_pilot import inputs

ENDS = ("soft", "crash", "escape", "timeout")
EXPOSURE = ("absent", "alias", "exact")


def run_js(timer, request):
    """Bundle in memory. No file with training data is created or sent outside this machine."""
    with timer.batch():
        sources = ['"use strict";', trainer_source(),
                   (ROOT / "web/altitude/flight.js").read_text(encoding="utf8"),
                   (ROOT / "web/altitude/experiments.js").read_text(encoding="utf8"),
                   (ROOT / "tools/altitude_engine_check.js").read_text(encoding="utf8")]
        if request.get("mode") == "interface":
            sources.append((ROOT / "web/altitude/reader.js").read_text(encoding="utf8"))
            sources.append((ROOT / "web/altitude/clearance.js").read_text(encoding="utf8"))
            sources.append((ROOT / "tools/altitude_reader_check.js").read_text(encoding="utf8"))
        invocation = b"engine(" + canonical(request) + b").catch(e => { console.error(e); process.exitCode=1; });\n"
        program = "\n".join(sources).encode("utf8") + b"\n" + invocation
        allowance = min(138, timer.end - monotonic() - 3)
        if allowance < 5:
            raise Pause("insufficient time for offline engine")
        node = [*command("altitude_engine_check.js")[:-1], "-"]
        try:
            response = subprocess.run(node, cwd=ROOT, input=program, capture_output=True,
                                      env=environment(allowance - 2), timeout=allowance,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise Pause("offline engine time limit") from exc
        timer.check()
        if response.returncode:
            raise ValueError("JavaScript check failed\n" + response.stderr.decode("utf8", "replace")[-1600:])
        require(0 < len(response.stdout) < 2_000_000, "unexpected offline engine output")
        data = json.loads(response.stdout)
        require(data["rss"] + (working_set_peak() or 0) < 900 * 2**20, "engine memory")
        return data


def path_proof(stream, trip, point, checker, visits, mapping):
    h, v, f = trip.finish
    fields = bytearray((len(trip.actions), ENDS.index(trip.outcome), point.tick if point else 0, h, v+32, f))
    for t, state, mask, action in trip.positions():
        edge = checker.edge(state, 25-t, action)
        before = minimum_fuel(*state[:2], 25-t)
        cost = before if before < INF else 255
        after = minimum_fuel(*edge.after[:2], 24-t) if not edge.outcome else INF
        expected = after if after < INF else 255
        fields.extend((mask, action, EXPOSURE.index(visits.kind(state)), edge.viable, mapping(*state),
                       cost, expected))
    stream.update(fields)


def pilot(timer):
    with timer.batch():
        previous = Study.open(Reader(timer))
        cfg, pair, pools = inputs(previous)
        spec = pilot_spec()
        require(pair == ("PT01", *spec["seeds"]) and len(pair) == 3, "unexpected engineering sample")
        mapping = fuel_key(cfg["arms"]["live"]["fuel"])
        checker = Inspector(timer.check)
        dev = [tuple(s) for group in pools["dev"] for s in group]
        require(len(dev) == 355 and all(point[0] <= 16 for point in dev), "development launches only")
    rows, _, _, visited, signature = observe(cfg, pair, pools["train"], timer)
    with timer.batch():
        manifest = entry(spec, [signature])
        request = dict(mode="pilot", name=pair[0], entry=manifest, profile=cfg["profile"], starts=dev)
        require(len(rows) == len(visited) == 4, "incomplete pilot")
        policies = {(r["seed"], r["method"]): r["policy"] for r in rows}
        digest = sha256()
    flights = ticks = 0
    for arm in ("live", "peer"):
        for student in pair[1:]:
            with timer.batch():
                policy = decode(policies[student, arm], mapping, timer.check)
                history = visited[student, arm]
                for j, start in enumerate(dev):
                    if not j % 24:
                        timer.check()
                    trips = all_orders(policy, start)
                    events = checker.observe(trips, history, ORDERS)
                    for flight, point in zip(trips, events, strict=True):
                        path_proof(digest, flight, point, checker, history, mapping)
                        flights += 1
                        ticks += len(flight.actions)
    expected = dict(steps=160000, flights=flights, ticks=ticks, sha256=digest.hexdigest())
    print("PT01 development only | two-way exercise SHA-256", signature,
          "| Python steps", expected["steps"], "| flights", flights, "| ticks", ticks, flush=True)
    start = monotonic()
    observed = run_js(timer, request)
    print("Offline engine", observed, "s", round(monotonic()-start, 3))
    require(observed["result"] == expected, "offline engine disagrees on practice or flight details")
    print("All 21 masks per row, paid states, development decisions, first losses and suffix checks agree.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, allow_acceptance=True)
    with exclusive():
        timer.begin()
        pilot(timer)
        print("Wall s", round(monotonic()-start, 3), "| batches", timer.batches,
              "| max s", round(timer.max_elapsed, 3), "| parent peak B", working_set_peak())


if __name__ == "__main__":
    main()
