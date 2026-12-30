"""Reconstruct the sealed NH strategies and check their six-order high-start landings."""

import argparse
from collections import defaultdict
from time import monotonic
import zlib

from ..codec import canonical, fingerprint
from ..replication.enrollment import NAMES, require
from ..runtime import checkpoint, exclusive, working_set_peak
from .capacity import COMPLETE, HIGH, INDEX, LIMIT, MATCH, PRIOR, SEQUENCE
from .estimation import primary
from .protocol import Budget
from .workflow import initialize, open_store, practice, replay, score, verify

WRITES = ("bind", "practice", "verify", "score")
READS = ("preflight", "summary", "replay")
POST = ("analyze", "combine", "view")
PAGES = ("render", "report")


class Progress:
    """Charge wall time and deterministic re-execution separately from scientific sample size."""

    def __init__(self, timer, stage, command=None, quiet=False):
        self.timer = timer
        self.stage = stage
        self.command = command
        self.quiet = quiet
        self.begin = monotonic()
        self.costs = defaultdict(lambda: [0, 0., 0., 0.])
        self.steps = self.original = self.flights = self.ticks = 0

    def cost(self, name, pair, costs):
        require(1 <= pair <= 10 and len(costs) == 4, "incomplete reciprocal pair")
        for arm, row in zip(("live", "live", "peer", "peer"), costs, strict=True):
            total = self.costs[arm]
            total[0] += 40000
            self.steps += 40000
            for j, seconds in enumerate(row, 1):
                total[j] += seconds
        if not self.quiet and pair in (5, 10):
            print("Decoded", name, "pair", pair, "of 10 | cumulative deterministic steps", self.steps,
                  "| elapsed s", round(monotonic() - self.begin, 3), "| peak B", working_set_peak(),
                  flush=True)

    def record(self, label, index, count):
        self.timer.check()
        if self.command:
            checkpoint(self.timer.root, self.command, "1151", label, index, count)

    def verified(self, stage, name, *, old_flights=0, flights=0, ticks=0):
        self.original += old_flights
        self.flights += flights
        self.ticks += ticks
        self.record(stage + " " + name + " in memory", NAMES.index(name) + 1, len(NAMES))
        if not self.quiet:
            print("Checked", stage, name, "in memory | old flights", self.original,
                  "| high flights", self.flights, "| high ticks", self.ticks, flush=True)

    def saved(self, key):
        self.record("sealed " + key, SEQUENCE.index(key) + 1, len(SEQUENCE))
        if not self.quiet:
            print("Sealed", key, "| 1151 bytes including any interrupted write", self.timer.new_bytes,
                  flush=True)

    def finish(self):
        if self.quiet:
            return
        for arm, (steps, training, teacher, audited) in self.costs.items():
            print(arm, "reconstructed steps", steps, "| training, teacher within training, audited s",
                  *(round(x, 6) for x in (training, teacher, audited)))
        if self.steps:
            print("New paid steps 0 | deterministic steps", self.steps, "| original flights", self.original,
                  "| high flights", self.flights, "| high ticks", self.ticks)


def show(result):
    def value(n):
        return 100 * n / result["denominator"]

    lo, hi = map(value, result["bootstrap"]["interval"])
    live, peer, gap = (value(result[k]) for k in ("live", "peer", "delta"))
    print("NH at heights 21-24 | all six orders on the same student and launch | equal buckets")
    print(f"Live {live:.6f}% | peer {peer:.6f}% | gap {gap:+.6f} pp | 95% [{lo:+.6f}, {hi:+.6f}]")
    print("Split W/T/L", *result["signs"], "| pooled practice", result["matched"],
          "| matched splits", result["matched_splits"], "| constant differences", result["no_variation"])
    print("Decision", result["decision"], result["reason"], "| exact summary SHA-256", fingerprint(result))


def parse(argv):
    parser = argparse.ArgumentParser(prog="run.py altitude", description=__doc__, allow_abbrev=False,
                                     epilog="For a single flight and its first loss, run altitude case --help.")
    parser.add_argument("stage", choices=READS + WRITES + POST + PAGES,
                        help="render reads the signed analysis, report rebuilds both complete panels")
    parser.add_argument("--minutes", type=float, help="wall allowance for the entire invocation")
    parser.add_argument("--resume", action="store_true", help="reuse completed verify or score blocks")
    parser.add_argument("--blocks", type=int, help="stop after this many new verify or score blocks")
    parser.add_argument("--split", choices=NAMES, metavar="NHxx",
                        help="verify the full four-split block containing this split")
    parser.add_argument("--reference", action="store_true", help="replay with the reference trainer")
    parser.add_argument("--pooled", action="store_true", help="also repeat the entire reference practice gate")
    parser.add_argument("--json", action="store_true", help="machine-readable summary or full verified view")
    parser.add_argument("--panel", choices=("NH", "SH"), help="analyze one whole panel before combine")
    parser.add_argument("--cross-engine", action="store_true", help="also compare the independent Node.js replay")
    parser.add_argument("--check", action="store_true", help="recompute and compare without changing reports")
    args = parser.parse_args(argv)
    stage = args.stage
    if ((args.resume or args.blocks is not None) and stage not in ("verify", "score")
            or (args.split or args.reference or args.pooled) and stage != "replay"
            or args.panel and stage != "analyze"
            or args.cross_engine and stage not in ("analyze", "report")
            or args.check and stage not in ("analyze", *PAGES)
            or args.json and stage not in ("summary", "view")):
        parser.error("option unavailable for this stage")
    if args.blocks is not None and not 1 <= args.blocks <= len(PRIOR if stage == "verify" else HIGH):
        parser.error("invalid number of blocks")
    if args.minutes is None:
        if stage in ("analyze", "report"):
            args.minutes = 240 if args.panel else 480
        elif stage in ("summary", "view", "combine", "render"):
            args.minutes = 10
        else:
            args.minutes = 300 if stage == "replay" and args.pooled else 180
    return args


def resume_command(args):
    stage = "preflight" if args.stage == "bind" else args.stage
    parts = ["python", "-S", "-B", "run.py", "altitude", stage, "--minutes", str(args.minutes)]
    if args.stage in ("verify", "score"):
        parts.append("--resume")
    if args.blocks is not None:
        parts.extend(["--blocks", str(args.blocks)])
    if args.split:
        parts.extend(["--split", args.split])
    if args.reference:
        parts.append("--reference")
    if args.pooled:
        parts.append("--pooled")
    if args.panel:
        parts.extend(["--panel", args.panel])
    if args.cross_engine:
        parts.append("--cross-engine")
    if args.check:
        parts.append("--check")
    return " ".join(parts)


def execute(args, store, log):
    stage = args.stage
    if stage in PAGES:
        from .render import execute as offline
        return offline(store, args, log.command)
    if stage in POST:
        from .analysis import execute as post
        return post(store, args, log.command)
    if stage == "preflight":
        print("Program SHA-256", store.program.identity.hex())
        print("Planned bytes", COMPLETE, "| including temporary and interruption", LIMIT)
        print("Worst remaining bytes", store.timer.space())
        print("Reference gate", MATCH in store.records, "| old panel", store.ready,
              "| high index", INDEX in store.records, "| next", store.next_key)
        print("Temporary", store.pending is not None, "| isolated prefix", store.fragment is not None)
    elif stage == "bind":
        initialize(store, log)
    elif stage == "practice":
        print("Reference splits newly checked", practice(store, log))
    elif stage in ("verify", "score"):
        operation = verify if stage == "verify" else score
        print("New complete blocks", operation(store, log, limit=args.blocks, resume=args.resume))
    elif stage == "replay":
        n = replay(store, log, split=args.split, reference=args.reference, pooled=args.pooled)
        print("Read-only replay verified full counts and ordered trajectories for", n, "splits")
    else:
        require(stage == "summary", "unknown high-start stage")
        result = primary(store)
        if args.json:
            return canonical(result).decode("utf-8")
        show(result)


def main(argv, start):
    if argv[:1] == ["case"] or argv[:2] == ["--json", "case"]:
        from .case_cli import main as replay_case
        args = argv[1:] if argv[0] == "case" else ["--json", *argv[2:]]
        return replay_case(args, start)
    args = parse(argv)
    timer = Budget(args.minutes, start=start,
                   allow_acceptance=args.stage in (*READS, *PAGES, "view", "combine") or args.check)
    timer.check()
    with exclusive(timer.root):
        store = open_store(timer)
        if not args.json:
            print("1151 | four-digit B", timer.used_bytes, "| since 013 B", timer.since,
                  "| study B", timer.new_bytes, flush=True)
        log = Progress(timer, args.stage, resume_command(args), args.json)
        try:
            result = execute(args, store, log)
            timer.check()
        except zlib.error as exc:
            raise ValueError("invalid compressed policy") from exc
        finally:
            log.finish()
    if args.json:
        print(result)
    else:
        print("Elapsed s", round(monotonic() - start, 3), "| batches", timer.batches,
              "| max batch s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())
