"""Cross-check an entire ordered path stream with the offline JavaScript decisions.

By default Python generates each split. With --train-js, Node independently
rebuilds practice and Python checks the resulting transcript. The parent
blocks for each child. A separate Node process receives only the frozen
policies, roster and launch list for scoring. An optional deletion audit can
publish a small aggregate receipt after full verification.
"""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
import argparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"

from autocurriculum.codec import canonical, hash_file, read_json
from autocurriculum.orders.inputs import Panel
from autocurriculum.precision.run import label
from autocurriculum.replication.cli import Progress
from autocurriculum.replication.enrollment import ARMS, NAMES, materialize, require
from autocurriculum.replication.evidence import INDEX, RESULT, TOTAL, Store, Y
from autocurriculum.replication.patterns import EVENTS
from autocurriculum.replication.practice import reconstruct
from autocurriculum.replication.protocol import Budget, Study, checked
from autocurriculum.replication.workflow import check_program
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from autocurriculum.support.codec import separate
from autocurriculum.support.workflow import load
from tools.replication_node import command, environment, packet_batch
from tools.replication_decisions import publish as publish_decisions
from tools.replication_observer import Footprints
from tools.replication_projection import Projection, legacy
from tools.replication_teacher import Trainer, pilot

SH = tuple(f"SH{i+1:02}" for i in range(36))


def node(timer, name, starts, arms, members, *, project=False):
    def read():
        timer.check()
        packet = canonical(dict(starts=starts, name=name, arms=arms, project=project,
                                members=[[seed, *words] for seed, words in members]))
        left = min(138, timer.end-monotonic()-3)
        if left < 5:
            raise Pause("insufficient time for one split")
        status = subprocess.run(command("replication_flights.js"), env=environment(left-2), cwd=ROOT,
                                timeout=left, capture_output=True, input=packet,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        timer.check()
        if status.returncode:
            raise ValueError("JavaScript stopped. " + status.stderr.decode("utf8", "replace"))
        require(0 < len(status.stdout) <= 2_000_000, "unexpected response size")
        reply = json.loads(status.stdout)
        require(reply["name"] == name and reply["totalFlights"] == 20*len(arms)*21*355*16,
                "incomplete independent replay")
        return reply

    return packet_batch(timer, name+" Node flights", 0, read)


def historical(timer, name, archive=None):
    with timer.batch():
        if archive is None:
            archive = Panel(timer, "SH")
        groups = archive.starts(name)
        starts = tuple(x for group in groups for x in group)
        members = {}
        arms = (*ARMS, "clock")
        manifest = read_json(ROOT / "versions/032/manifest.json")
        key = "report/retention.json"
        expected = read_json(checked(ROOT / key, manifest["outputs"][key]))["summary"]
        key = "runs/1149/"+name+".bin"
        body = checked(ROOT / key, manifest["records"][key]).read_bytes()
    for group in archive.jobs[name]:
        with timer.batch():
            rows, _, bundle = load(archive.ctx, group, archive.lock["files"][label(group)])
            policies = separate(bundle["stream"], len(rows))
            for row, text in zip(rows, policies, strict=True):
                if row["method"] in arms:
                    members[row["seed"], row["method"]] = text
    values = [(seed, tuple(members[seed, method] for method in arms)) for seed in archive.splits[name]]
    reply = node(timer, name, starts, arms, values, project=True)
    require(bytes.fromhex(reply["digest"]) == body[40:72], "different 032 ordered words")
    with timer.batch():
        key = "report/retention_students.csv"
        path = checked(ROOT / key, manifest["outputs"][key])
    cells = legacy(timer, reply, archive.splits[name], path, starts, values)
    for j, row in enumerate(expected["splits"][name]):
        require(row[6] == cells["J", j, "both"] and row[7] == cells["S", j, "both"],
                "different 032 paired history")
    for k, arm in enumerate(arms):
        for j, row in enumerate(expected["splits"][name]):
            require(row[k] == reply["stats"][arm]["J"][j]
                    and row[k+3] == reply["stats"][arm]["S"][j], "different 032 history")
    print(name, "old 032 words and all J/S data match", reply["totalFlights"], "flights",
          reply["totalSteps"], "steps, peak bytes", reply["peak"], "path digest", reply["paths"],
          flush=True)
    return reply


def compare_report(analysis, rows, arms, course=None):
    for arm in arms:
        slot = "a" if arm == "live" else "b"
        for j, row in enumerate(analysis["curves"]):
            for key in ("J", "S"):
                require(sum(r["stats"][arm][key][j] for r in rows) == row[key][slot],
                        "different trajectory mass in report")
                if course is not None:
                    actual = [sum(r["stats"][arm]["buckets"][key][j][b] for r in rows)
                              for b in range(5)]
                    require(actual == course[arm][key][j], "different bucket time course")
        for j, key in enumerate(EVENTS[:6]):
            require(sum(r["stats"][arm]["events"][j] for r in rows)
                    == analysis["events"][arm][key]["total"], "different event count")
    if arms == ARMS:
        for j, row in enumerate(analysis["curves"]):
            for key in ("J", "S"):
                require([r["stats"]["live"][key][j] - r["stats"]["peer"][key][j] for r in rows]
                        == row[key]["split"], "different paired time course")


def compare_census(store, rows, clock):
    tag = "clock" if clock else "primary"
    receipt = read_json(ROOT / "docs" / ("replication-paths-"+tag+".json"))
    require(receipt["program"] == store.study.identity.hex()
            and receipt["index"] == store.tags[RESULT if clock else INDEX].hex()
            and set(receipt["reader"]) == {"replication_geometry.py", "replication_paths.py",
                                          "replication_verify.py"}
            and all(hash_file(ROOT / "tools" / k) == h for k, h in receipt["reader"].items()),
            "changed independent decoder or evidence")
    for k, data in receipt["classifications"].items():
        for when, old in data.items():
            actual = Counter()
            for row in rows:
                actual.update(row["stats"][k]["kinds"][when])
            require(dict(actual) == old, "independent census of order classes changed")
    digest = sha256(b"".join(bytes.fromhex(row["paths"]) for row in rows)).hexdigest()
    require(digest == receipt["path_index"], "different actions or masks")
    require(sum(r["totalFlights"] for r in rows) == receipt["totals"]["flights"] and
            sum(r["totalSteps"] for r in rows) == receipt["totals"]["steps"], "coverage differs")
    print("All path tokens, launch classes and step totals agree.", digest)


def compare_branching(baseline, rows, labels=NAMES):
    """Check a forward, time-layered graph against both Python recursions."""
    require(labels in (SH, NAMES) and tuple(row["name"] for row in rows) == labels
            and baseline["positions"] == 255600,
            "incomplete choice comparison")
    levels = baseline["checkpoints"]
    require([row["step"] for row in levels] == [6000, 40000], "choice checkpoints")
    witnesses = {}
    total = largest = 0
    for point in levels:
        step = point["step"]
        groups = [[r["stats"][arm]["branching"][str(step)] for r in rows] for arm in ARMS]
        first = {}
        for k, arm in enumerate(ARMS):
            for j, data in enumerate(groups[k]):
                total += data["nodes"]
                largest = max(largest, data["max"])
                require(data["students"] == 20 and data["counts"].keys() == point["measures"].keys(),
                        "choice coverage")
                for label, evidence in data["examples"].items():
                    item = dict(evidence)
                    rank = j, item.pop("member"), item.pop("position"), k
                    if label not in first or rank < first[label]:
                        first[label] = rank
                        witnesses[label+"_"+str(step)] = dict(item, split=labels[j], arm=arm, step=step)
        for name, row in point["measures"].items():
            raw = [sum(d["counts"][name][0] for d in group) for group in groups]
            a, b = [[d["counts"][name][1] for d in group] for group in groups]
            require(raw == row["raw"] and sum(a) == row["a"] and sum(b) == row["b"]
                    and [x-y for x, y in zip(a, b, strict=True)] == row["split"],
                    "different choice count " + name)
    require(witnesses == baseline["witnesses"] and largest == baseline["largest_graph"]
            and total == baseline["reached_nodes"], "different reachable states or witness")
    print("All choice bounds and first discrepancies agree.", total, "nodes, largest", largest,
          "witness paths", len(witnesses))


def verify(timer, names, clock, report, train_js, sensitivity=None):
    arms = ("clock",) if clock else ARMS
    with timer.batch():
        study = Study.open(timer)
        store = Store(study, primary_only=not clock)
        require(INDEX in store.data and (not clock or RESULT in store.data), "missing release")
        store.gate(clock=clock)
    progress = Progress(timer, "javascript")
    trainer = Trainer() if train_js else None
    visits = report and train_js and not clock
    projection = Projection(arms, study.plan["secondary"]["prior_coordinates"], visits) if report else None
    results = []
    for name in names:
        footprints = Footprints() if visits else None
        if trainer is None:
            training = reconstruct(study, name, clock=clock, progress=progress.cost)
        else:
            observe = footprints.add if footprints else None
            training = trainer.reconstruct(study, name, clock, observe=observe)
        with timer.batch():
            if clock:
                require(training.digest == store.clock_training(name), "clock practice disagreement")
            else:
                require(training.receipt(study.plan["match"]) == store.training(name),
                        "primary practice disagreement")
            members = training.policies(arms)
            groups = materialize(study.panel[name], "sealed")
            starts = tuple(x for group in groups for x in group)
        data = node(timer, name, starts, arms, members, project=report)
        with timer.batch():
            if not clock:
                actual = bytes.fromhex(data["digest"] + data["counts"])
                require(actual == store.data[Y[name]], "different ordered observation " + name)
        if projection is not None:
            tails = [r["peer"]["tail_steps"] for r in training.rows["peer"]] if visits else None
            projection.accept(timer, name, study.panel[name]["seeds"], starts, data, footprints, tails, members)
        with timer.batch():
            print("Checked", name, data["totalFlights"], "flights", data["totalSteps"], "steps,",
                  data["milliseconds"], "Node ms, peak", data["peak"], flush=True)
            results.append(data)
    with timer.batch():
        if clock:
            digest = sha256(b"".join(bytes.fromhex(r["digest"]) for r in results)).digest()
            counts = [sum(r["stats"]["clock"]["counts"][j] for r in results) for j in range(5)]
            require(digest+TOTAL.pack(*counts) == store.data[RESULT], "fixed control stream changed")
        if names == NAMES:
            compare_census(store, results, clock)
        if report:
            released = read_json(ROOT / "report/replication.json")
            projection.compare(timer, released, ROOT / "report/replication_students.csv")
            compare_report(released["clock"]["analysis"] if clock else released["analysis"], results, arms,
                           None if clock else released["practice"]["course"])
            if not clock:
                compare_branching(released["choices"], results)
            print("Time courses and event counts agree with the release.")
        check_program(store)
        if trainer is None:
            progress.finish()
        else:
            require(trainer.pairs == len(names)*10 and trainer.steps == len(names)*len(arms)*800000,
                    "incomplete practice replay")
            trainer.finish()
    if report and not clock:
        analysis = released["analysis"]
        publish_decisions(timer, results, "NH", analysis["curves"][-1]["J"],
                          analysis["unweighted_counts"], sensitivity)
    if sensitivity:
        from tools.replication_deletions import new_panel
        new_panel(timer, store, results, released, sensitivity)
    print("Node peak bytes", max(r["peak"] for r in results), "flights",
          sum(r["totalFlights"] for r in results), "steps", sum(r["totalSteps"] for r in results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--old", choices=SH, help="one 032 pilot split")
    how.add_argument("--pilot", action="store_true", help="compare excluded PT01 practice in both languages")
    how.add_argument("--split", choices=NAMES, help="one primary split")
    how.add_argument("--all", action="store_true", help="complete primary audit")
    how.add_argument("--clock", action="store_true", help="complete fixed control audit")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--train-js", action="store_true", help="also use the independent JavaScript trainer")
    parser.add_argument("--sensitivity", choices=("write", "check"),
                        help="recompute deletion intervals after the complete new comparison")
    parser.add_argument("--minutes", type=float, default=150)
    args = parser.parse_args()
    if args.report and not (args.all or args.clock):
        parser.error("report verification requires all 36 splits")
    if args.train_js and (args.old or args.pilot):
        parser.error("--train-js is for 1150 replay")
    if args.sensitivity and not (args.all and args.report):
        parser.error("deletion checks require --all and --report")
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(timer.root):
        timer.begin()
        if args.old:
            historical(timer, args.old)
        elif args.pilot:
            with timer.batch():
                study = Study.open(timer)
            pilot(study)
        else:
            verify(timer, (args.split,) if args.split else NAMES, args.clock, args.report,
                   args.train_js, args.sensitivity)
    print("Elapsed", round(monotonic()-start, 3), "s. Longest", round(timer.max_elapsed, 3),
          "s. Batches", timer.batches, "parent peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(75)
