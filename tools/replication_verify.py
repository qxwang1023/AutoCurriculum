"""Read-only, direct flight verification of the 1150 evidence.

Use --pilot to exercise both implementations on excluded development data.
On enrolled students this tool requires the complete indexed observations.
No stored outcome bit is an input to a decision.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.codec import atomic, hash_file
from autocurriculum.orders.extension import transition
from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import ARMS, NAMES, materialize
from autocurriculum.replication.evidence import INDEX, RESULT, Store, Y
from autocurriculum.replication.practice import reconstruct
from autocurriculum.replication.protocol import Budget, Study, plain
from autocurriculum.replication.workflow import check_program
from autocurriculum.retention.flight import Frame, GROUPS
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from autocurriculum.support.registry import assignment
from tools import replication_geometry as geometry
from tools import replication_pilot
from tools.replication_paths import (ACTIONS, ALL, JOINT, LABELS, advance, check, decode,
                                     direct, lookup)

WIDTHS = (107, 89, 71, 53, 35)
WORDS = struct.Struct(">355H")


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")


def legal_dispatch():
    """Build a separate inverse index. Check all 14 reachable fuel/mask pairs."""
    library = {}
    for f in range(3):
        for m in range(2 << f):
            out = [0, 0, 0]
            for j, table in enumerate(ACTIONS):
                out[table[f][m]] += 2**j
            by_action = tuple((a, flags) for a, flags in enumerate(out) if flags)
            check(by_action == GROUPS[f][m], "incorrect action table")
            library[f, m] = by_action
    return library


def check_rows(rows, table, tick):
    """Check all decoded entries, including those not queried in any flight."""
    other = {}
    for key, history in table.items():
        mask = history[tick]
        if mask:
            number, group = divmod(key, 8)
            height, speed = divmod(number, 64)
            other[height, speed-32, group] = mask
    check(rows == other, "frame allocation or maximizers changed")


def check_tree(starts, engine, table, tick, dispatch):
    """Induct on elapsed ticks. Audit each reached (state, remaining time, lane).

    Independent direct trajectories establish complete paths and terminal words.
    Here the active and successful lanes in the fast evaluator must also agree
    at every node, so even a changed prefix with the same outcome is detected.
    """
    pending = dict.fromkeys(starts, ALL)
    nodes = branches = 0
    for left in range(24, 0, -1):
        after = {}
        for state, active in pending.items():
            seen, hits = engine.memo[state, left]
            check(seen == active and hits & ~active == 0, "missing or extra decision lanes")
            mask = lookup(table, state, tick)
            check(engine.policy.mask(state) == mask, "different queried mask")
            expected = 0
            nodes += 1
            for action, flags in dispatch[min(state[2], 2), mask]:
                keep = flags & active
                if not keep:
                    continue
                branches += 1
                successor, kind = advance(state, action, left)
                label = "" if kind is None else LABELS[kind]
                check(transition(state, action, left) == (successor, label), "physical step")
                if kind is None:
                    after[successor] = after.get(successor, 0) | keep
                    expected |= keep & engine.memo[successor, left-1][1]
                elif kind == 0:
                    expected |= keep
            check(hits == expected, "incorrect suffix outcome")
        pending = after
        if not pending:
            break
    check(not pending and nodes == len(engine.memo), "incorrect decision tree coverage")
    return nodes, branches


def hits(words):
    offset = 0
    counts = []
    for size in WIDTHS:
        total = 0
        for word in words[offset:offset+size]:
            total += all(word & (1 << bit) for bit in JOINT)
        counts.append(total)
        offset += size
    check(len(words) == offset, "truncated final frame")
    return counts


class Audit:
    def __init__(self, study, name, groups):
        self.study = study
        self.name = name
        self.starts = tuple(tuple(x) for group in groups for x in group)
        check(tuple(map(len, groups)) == WIDTHS and len(set(self.starts)) == 355,
              "unknown launch inventory")
        self.dispatch = legal_dispatch()
        self.paths = sha256()
        self.words = sha256()
        self.counts = bytearray()
        self.kinds = {}
        self.measured = Counter()

    def member(self, seed, arm, encoded):
        guard = self.study.timer.check
        mapping = fuel_key(self.study.original["arms"][arm]["fuel"])
        frames = checked_frames(encoded, guard)
        table = decode(encoded)
        kinds = self.kinds.setdefault(arm, dict(all=Counter(), final=Counter()))
        for h in (self.words, self.paths):
            h.update(wire([self.name, seed, arm]))
        for tick, rows in enumerate(frames):
            guard()
            check_rows(rows, table, tick)
            engine = Frame(Policy(mapping, rows))
            observed = engine.evaluate(self.starts)
            outcomes, traces, classified = direct(table, tick, self.starts)
            if list(observed) != outcomes:
                raise ValueError(f"different outcomes at {self.name} {seed} {arm} {tick}")
            n, edges = check_tree(self.starts, engine, table, tick, self.dispatch)
            self.paths.update(traces)
            self.words.update(WORDS.pack(*outcomes))
            self.measured.update(frames=1, rows=len(rows), nodes=n, branches=edges,
                                 flights=355*16, steps=len(traces)-355*16)
            kinds["all"].update(classified)
            if tick == 20:
                kinds["final"].update(classified)
        return hits(outcomes)

    def student(self, seed, members):
        results = []
        for arm, policy in members:
            with self.study.timer.batch():
                results.append(self.member(seed, arm, policy))
        for bucket in zip(*results, strict=True):
            self.counts.extend(bucket)

    def summary(self):
        return dict(split=self.name, ordered=self.words.hexdigest(), paths=self.paths.hexdigest(),
                    measured=self.measured, kinds=self.kinds)


def timings(costs):
    return [round(sum(x), 6) for x in zip(*costs, strict=True)]


def pilot(study, before):
    """Only the registered excluded pair. Never supply an NH list or use a sealed grade."""
    spec = study.plan["sample"]["pilot"]
    pair = ("PT01", *spec["seeds"])
    timer = study.timer
    with timer.batch():
        lists = assignment("PT01", spec["split"])
        alternate = geometry.reconstruct(spec["split"], geometry.buckets(geometry.budget_sets(timer.check)))
        check(wire(lists["dev"]) == wire(alternate["dev"]), "wrong development data")
    rows = replication_pilot.compare(study, before)
    audit = Audit(study, pair[0], alternate["dev"])
    for student in pair[1:]:
        items = [(row["method"], row["policy"]) for row in rows if row["seed"] == student]
        check(tuple(k for k, _ in items) == ARMS, "incomplete engineering student")
        audit.student(student, items)
    check(len(audit.counts) == 20, "wrong engineering pairing")
    print("Excluded PT01 matched. 640000 engineering steps. Development paths only.",
          dict(audit.measured), "trace digest", audit.paths.hexdigest())


def split(store, name, populations, clock):
    study = store.study
    record = reconstruct(study, name, reference=True, clock=clock)
    with study.timer.batch():
        if clock:
            check(record.digest == store.clock_training(name), "changed clock practice")
        else:
            check(record.receipt(study.plan["match"]) == store.training(name), "changed paired practice")
        spec = study.panel[name]
        sealed = geometry.reconstruct(spec["seed"], populations)["sealed"]
        check(wire(sealed) == wire(materialize(spec, "sealed")), "changed held-out assignment")
        audit = Audit(study, name, sealed)
        arms = ("clock",) if clock else ARMS
    for j, seed in enumerate(spec["seeds"]):
        items = []
        for arm in arms:
            member = record.rows[arm][j]
            check((member["seed"], member["method"]) == (seed, arm), "member order")
            items.append((arm, member["policy"]))
        audit.student(seed, items)
    with study.timer.batch():
        if not clock:
            check(audit.words.digest() + audit.counts == store.data[Y[name]], "wrong observation bytes")
        expected = 20 * len(arms) * 21 * 355 * 16
        check(audit.measured["flights"] == expected, "incomplete flight census")
    return audit, timings(record.costs)


def archive(store, reports, clock, write):
    """One complete independent census, separate from both raw observations and inference."""
    check([r["split"] for r in reports] == list(NAMES), "partial direct audit")
    key = RESULT if clock else INDEX
    label = "clock" if clock else "primary"
    source = ("replication_geometry.py", "replication_paths.py", "replication_verify.py")
    target = ROOT / "docs" / ("replication-paths-" + label + ".json")
    temp = target.with_name("." + target.name + ".tmp")
    check(plain(target.parent) and plain(target) and plain(temp) and not temp.exists(),
          "unsafe audit destination")
    totals = Counter()
    kinds = {}
    for item in reports:
        totals.update(item["measured"])
        for arm, counts in item["kinds"].items():
            rows = kinds.setdefault(arm, dict(all=Counter(), final=Counter()))
            for field in rows:
                rows[field].update(counts[field])
    for arm, row in kinds.items():
        check(sum(row["all"].values()) == 255600*21 and sum(row["final"].values()) == 255600,
              "incomplete census " + arm)
    data = dict(schema=1, study="1150", stage=label, program=store.study.identity.hex(),
                index=store.tags[key].hex(), reader={f: hash_file(ROOT / "tools" / f) for f in source},
                totals=totals, classifications=kinds,
                path_index=sha256(b"".join(bytes.fromhex(r["paths"]) for r in reports)).hexdigest(),
                digest=sha256(wire(reports)).hexdigest())
    content = wire(data) + b"\n"
    if write and not target.exists():
        store.timer.check()
        atomic(target, content)
    check(target.read_bytes() == content, "published path audit mismatch")
    print("Verified", target.name, len(content), "bytes", sha256(content).hexdigest())


def confirm(study, names, clock, receipt):
    timer = study.timer
    with timer.batch():
        store = Store(study, primary_only=not clock)
        check(INDEX in store.data and (not clock or RESULT in store.data and names == NAMES),
              "complete indexed evidence required")
        store.gate(clock=clock)
        population = geometry.buckets(geometry.budget_sets(timer.check))
    panels = []
    totals = Counter()
    final = sha256()
    counts = [0]*5
    for name in names:
        start = monotonic()
        audit, costs = split(store, name, population, clock)
        if clock:
            final.update(audit.words.digest())
            for j in range(5):
                counts[j] += sum(audit.counts[j::5])
        report = audit.summary()
        panels.append(report)
        totals.update(audit.measured)
        print(wire(report).decode("ascii"))
        print("Checked", name, "training/teacher/audited seconds", *costs, "wall",
              round(monotonic()-start, 3), "s. Peak", working_set_peak(), "bytes", flush=True)
    with timer.batch():
        if clock:
            check(final.digest()+struct.pack(">5I", *counts) == store.data[RESULT],
                  "wrong pooled clock evidence")
        check_program(store)
        if receipt:
            archive(store, panels, clock, receipt == "write")
    print("Summary", wire(totals).decode("ascii"), "practice replay",
          len(names)*(1 if clock else 2)*20*40000, "steps. Audit", sha256(wire(panels)).hexdigest())


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=180)
    p.add_argument("--first", choices=NAMES)
    p.add_argument("--last", choices=NAMES)
    p.add_argument("--all", action="store_true")
    p.add_argument("--clock", action="store_true", help="all indexed clock evidence")
    p.add_argument("--pilot", action="store_true", help="just the excluded development pair")
    p.add_argument("--receipt", choices=("write", "check"),
                   help="publish once or compare the complete independent path census")
    args = p.parse_args()
    if sum((args.all, args.clock, args.pilot, bool(args.first))) != 1 or (args.last and not args.first):
        p.error("choose --pilot, --all, --clock or --first NHxx [--last NHyy]")
    if args.receipt and not (args.all or args.clock):
        p.error("a path receipt requires --all or --clock")
    names = NAMES
    if args.first:
        end = args.last or args.first
        if end < args.first:
            p.error("reversed range")
        names = NAMES[NAMES.index(args.first):NAMES.index(end)+1]
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    before = replication_pilot.interrupted(start, args.minutes) if args.pilot else None
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            study = Study.open(timer)
        if args.pilot:
            pilot(study, before)
        else:
            confirm(study, names, args.clock, args.receipt)
    print("Elapsed", round(monotonic()-start, 3), "s. Longest", round(timer.max_elapsed, 3),
          "s. Batches", timer.batches, "peak bytes", working_set_peak())


if __name__ == "__main__":
    try:
        run()
    except Pause as reason:
        print(reason, file=sys.stderr)
        raise SystemExit(75)
