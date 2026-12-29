"""Calibrate the prospective choice audit against 032, without running a new classroom.

For each historical split, Node checks the original 1149 ordered digest and all
21 frames. At two checkpoints a separate, layered choice graph must agree
with the Python landing probability and reachability recursions. The short
--witness check uses only Python and needs no training or JavaScript runtime.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import atomic, canonical
from autocurriculum.orders.inputs import Panel
from autocurriculum.replication.blocks import Location
from autocurriculum.replication.choices import Bounds, FIELDS, tables
from autocurriculum.replication.enrollment import ARMS, require
from autocurriculum.replication.patterns import CUTS
from autocurriculum.replication.protocol import Budget, FRAMES, plain
from autocurriculum.retention.flight import Frame, six
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools.replication_endpoint import baseline_inventory, verified
from tools.replication_languages import SH, compare_branching, historical
from tools.replication_decisions import publish as publish_decisions
from tools.replication_paths import LABELS, ORDERS, advance


def short_paths(policy, start):
    """Track exactly which fixed orders can produce each greedy action sequence."""
    require(0 <= start[2] <= 3, "short example requires at most three fuel units")

    def visit(state, orders, prefix):
        mask = policy.mask(state)
        choices = [a for a in range(min(2, state[2])+1) if not mask or mask & (1 << a)]
        selected = {order: next(int(c) for c in order if int(c) in choices) for order in orders}
        for thrust in choices:
            keep = tuple(order for order, move in selected.items() if move == thrust)
            after, status = advance(state, thrust, 24-len(prefix))
            path = prefix + [dict(state=list(state), mask=mask, action=thrust, after=list(after),
                                  end="" if status is None else LABELS[status])]
            if status is None:
                yield from visit(after, keep, path)
            else:
                yield path, keep

    yield from visit(start, ORDERS, [])


def witness(archive, original):
    """Follow the single archived six-pass loss, including orders that coincide."""
    proof = json.loads((ROOT/"docs/replication-branches-sh.json").read_bytes())
    example = proof["choices"]["witnesses"]["loss_6000"]
    name, seed, start = "SH32", 6093455561, (1, 0, 3)
    require(proof["panel"] == "SH" and example == dict(
        split=name, seed=seed, start=list(start), step=6000, bucket=4, index=1, arm="live",
        fixed_passes=6, path=example["path"]), "different witness")
    require(archive.starts(name)[3][1] == start, "wrong held-out launch")
    group = archive.jobs[name][archive.splits[name].index(seed)//2]
    pupil, = [m for m in archive.members(group) if m.arm == "live" and m.seed == seed]
    policy = pupil.policy(3)
    require(original["curves"][3]["steps"] == 6000 and six(Frame(policy).land(start)) == 63,
            "expected six soft landings")
    paths = list(short_paths(policy, start))
    require(sorted(o for _, orders in paths for o in orders) == list(ORDERS), "fixed order lost")
    require(all(path[-1]["end"] == "soft" for path, orders in paths if orders),
            "different fixed outcome")
    require((example["path"], ()) in paths and example["path"][-1]["end"] == "crash",
            "adaptive failure disappeared")
    print(name, seed, "live at step 6000, launch", start)
    for path, orders in paths:
        print(" ".join(orders) or "no fixed order", "->", "".join(str(m["action"]) for m in path),
              path[-1]["end"])
    print("Reported failure, changing priority during flight")
    for m in example["path"]:
        print(m["state"], "mask", m["mask"], "action", m["action"], "->", m["after"], m["end"])
    print("Each row counts a distinct action string. No probability is assigned to a row.")


def compare_split(archive, bounds, name, reply):
    timer = archive.timer
    with timer.batch():
        bounds.splits[name] = tables()
        points = [Location(x, b) for b, group in enumerate(archive.starts(name)) for x in group]
        starts = [cell.start for cell in points]
        seen = set()
        before = {t: {k: counts.copy() for k, counts in bounds.raw[t].items()} for t in CUTS}
        nodes = bounds.nodes
    for pair in archive.jobs[name]:
        with timer.batch():
            for person in archive.members(pair):
                if person.arm not in ARMS:
                    continue
                j = archive.splits[name].index(person.seed)
                require((person.arm, j) not in seen, "duplicate arm")
                seen.add((person.arm, j))
                for t in CUTS:
                    policy = person.policy(t)
                    words = Frame(policy).evaluate(starts)
                    bounds.observe(name, j, person.evidence, t, points, words, policy)
    with timer.batch():
        require(len(seen) == 40, "missing position")
        for t in CUTS:
            for arm in ARMS:
                record = reply["stats"][arm]["branching"][str(FRAMES[t])]
                nodes += record["nodes"]
                for key in FIELDS:
                    raw = bounds.raw[t][arm][key]-before[t][arm][key]
                    weight = bounds.splits[name][t][arm][key]
                    require([raw, weight] == record["counts"][key], "bound mismatch " + name)
        require(nodes == bounds.nodes, "different decision graph size")


def receipt(timer, rows, graph, write):
    path = ROOT / "docs/replication-branches-sh.json"
    tmp = path.with_name("."+path.name+".tmp")
    require(all(map(plain, (path.parent, path, tmp))) and not tmp.exists(), "unsafe destination")
    data = dict(schema=1, panel="SH", enrollment=0, calibration=True,
                flights=sum(r["totalFlights"] for r in rows),
                steps=sum(r["totalSteps"] for r in rows),
                path_index=sha256(b"".join(bytes.fromhex(r["paths"]) for r in rows)).hexdigest(),
                choices=graph)
    require(data["flights"] == 257644800, "incomplete SH replay")
    expected = canonical(data)+b"\n"
    if write and not path.exists():
        timer.check()
        atomic(path, expected)
    require(path.read_bytes() == expected, "historical choice calibration changed")
    print("Verified", path.name, len(expected), "bytes", sha256(expected).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = parser.add_mutually_exclusive_group(required=True)
    names.add_argument("--all", action="store_true")
    names.add_argument("--split", choices=SH)
    names.add_argument("--witness", action="store_true", help="print all greedy action sequences for the SH32 example")
    parser.add_argument("--receipt", choices=("write", "check"))
    parser.add_argument("--minutes", type=float, default=50)
    args = parser.parse_args()
    if args.receipt and not args.all:
        parser.error("the full historical panel is required for a receipt")
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            archive = Panel(timer, "SH")
            baseline = baseline_inventory(ROOT)
            key = "report/retention.json"
            original = json.loads(verified(ROOT, key, baseline["outputs"][key]))["summary"]
            bounds = Bounds(SimpleNamespace(timer=timer, panel=archive.splits))
        if args.witness:
            with timer.batch():
                witness(archive, original)
        results = []
        targets = SH if args.all else ([args.split] if args.split else [])
        for name in targets:
            reply = historical(timer, name, archive)
            compare_split(archive, bounds, name, reply)
            results.append(reply)
            print("Branching agrees.", name, "cumulative nodes", bounds.nodes, "elapsed",
                  round(monotonic()-start, 3), "s. Peak", working_set_peak(), flush=True)
        if args.all:
            with timer.batch():
                graph = bounds.finish(original)
                compare_branching(graph, results, SH)
                if args.receipt:
                    receipt(timer, results, graph, args.receipt == "write")
            publish_decisions(timer, results, "SH", original["primary"], original["unweighted_counts"]["J"],
                              args.receipt)
    print("Archived data. No new training. Elapsed", round(monotonic()-start, 3),
          "s. Longest", round(timer.max_elapsed, 3), "s. Batches", timer.batches,
          "parent peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(75)
