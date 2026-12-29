"""Confirm a frozen teaching effect with independent NH students and split assignments."""
import argparse
from collections import defaultdict
import os
from time import monotonic

from ..codec import canonical, fingerprint
from ..runtime import checkpoint, exclusive, working_set_peak
from .enrollment import NAMES, require
from .evidence import INDEX, RESULT, Store, layout
from .protocol import Budget, LIMIT, Study
from .statistics import primary
from .workflow import initialize, replay, score, train, verify

WRITES = ("register", "train", "verify", "score", "clock-train", "clock-verify", "clock-score")
READS = ("preflight", "summary", "replay", "clock-replay", "report", "view")


class Progress:
    """Separate operational timings from the scientific results. Never print interim grades."""

    def __init__(self, timer, stage, quiet=False, *, minutes=120):
        self.timer = timer
        self.stage = stage
        self.quiet = quiet
        self.minutes = minutes
        self.totals = defaultdict(lambda: [0, 0., 0., 0.])
        self.begin = monotonic()

    def cost(self, name, pair, costs):
        arms = ("live", "live", "peer", "peer") if len(costs) == 4 else ("clock", "clock")
        for arm, row in zip(arms, costs, strict=True):
            total = self.totals[arm]
            total[0] += 40000
            for j, x in enumerate(row, 1):
                total[j] += x
        if pair == 10 and not self.quiet:
            print("Decoded" if self.stage not in ("train", "clock-train") else "Trained",
                  name, arms[-1], "through pair 10, wall", round(monotonic()-self.begin, 3),
                  "s, peak", working_set_peak(), flush=True)

    def record(self, key, number, total):
        launcher = r".\run.cmd" if os.name == "nt" else "python -S -B run.py"
        flag = " --resume" if self.stage in ("train", "score", "clock-train") else ""
        # Memory-only verification starts from the first split after an interruption.
        # Preserve the invocation budget. The independently stored round deadline still applies.
        minutes = int(self.minutes) if self.minutes == int(self.minutes) else self.minutes
        checkpoint(self.timer.root, f"{launcher} replication {self.stage}{flag} --minutes {minutes}",
                   "1150", key, number, total)

    def saved(self, key):
        self.timer.check()
        self.record(key, int(key[1:3]), 6 if self.stage == "clock-train" else 36)
        if not self.quiet:
            print("Accepted", key, self.timer.new_bytes, "bytes in 1150", flush=True)

    def verified(self, name):
        self.timer.check()
        if self.stage in ("verify", "clock-verify", "clock-score"):
            self.record(name+" checked in memory", NAMES.index(name)+1, len(NAMES))
        if not self.quiet:
            print("Checked", name, "for", self.stage, flush=True)

    def finish(self):
        if not self.quiet:
            for arm, (steps, training, teacher, audited) in self.totals.items():
                print(arm, "interactions executed this pass", steps,
                      "train / teacher within train / through transcript check (s)",
                      *(round(x, 6) for x in (training, teacher, audited)))
            print("Only original practice adds students. Decoding and verification are replays."
                  if self.totals else "No numerical practice in this command.")


def show(result):
    denominator = result["denominator"]

    def percent(x):
        return 100*x/denominator

    low, high = result["bootstrap"]["interval"]
    print("NH 40,000 steps, 1127 minus peer on 089, same student and launch under all six orders")
    print(f"Live {percent(result['live']):.6f}% | peer {percent(result['peer']):.6f}%")
    print(f"Gap {percent(result['delta']):+.6f} pp, 95% [{percent(low):+.6f}, {percent(high):+.6f}]")
    print("Splits W/T/L", *result["signs"], "| students", *result["student_signs"])
    print("Practice", result["matched"], "| matched splits", result["matched_splits"], "/ 36")
    print("Decision", result["decision"], result["reason"], "| requires 27 wins and lower bound > 0")
    print("Primary SHA-256", fingerprint(result))


def execute(args, store, log):
    stage = args.stage
    clock = stage.startswith("clock-")
    operation = stage.removeprefix("clock-")
    if operation == "preflight":
        print("Registered program", store.study.identity.hex())
        print("Primary, optional and temporary bytes", *layout(), "of", LIMIT)
        print("Primary complete", INDEX in store.data, "| control complete", RESULT in store.data)
    elif operation == "register":
        initialize(store)
        print("Bound", store.study.identity.hex())
    elif operation == "train":
        print("New training splits", train(store, log, clock=clock, resume=args.resume))
    elif operation == "verify":
        n = verify(store, log, clock=clock)
        print("Newly verified splits", n, "| gate", store.gate(clock=clock).values())
    elif operation == "score":
        print("New evaluation splits", score(store, log, clock=clock, resume=args.resume))
    elif operation == "replay":
        n = replay(store, log, clock=clock, names=(args.split,) if args.split else NAMES,
                   reference=args.reference)
        print("Read-only replay verified", n, "complete splits")
    elif operation == "report":
        from .report import build
        build(store, log, verify=args.verify, reference=args.reference)
    elif operation == "view":
        from .report import view
        view(store)
    else:
        require(operation == "summary", "unknown replication stage")
        result = primary(store)
        if args.json:
            return canonical(result).decode("utf-8")
        show(result)


def main(argv, start):
    if argv and argv[0] == "case":
        return case_main(argv[1:], start)
    parser = argparse.ArgumentParser(prog="run.py replication", description=__doc__)
    parser.add_argument("stage", choices=READS + WRITES + ("case",))
    parser.add_argument("--minutes", type=float,
                        help="total wall budget in minutes, default 240 for report and 120 otherwise")
    parser.add_argument("--resume", action="store_true", help="continue a write-once training or scoring pass")
    parser.add_argument("--split", choices=NAMES, help="read-only replay of one primary split")
    parser.add_argument("--reference", action="store_true", help="use the reference student on replay or report")
    parser.add_argument("--verify", action="store_true", help="compare a full report rebuild without writing")
    parser.add_argument("--json", action="store_true", help="only the complete primary summary")
    args = parser.parse_args(argv)
    if args.minutes is None:
        args.minutes = 240 if args.stage == "report" else 120
    if ((args.resume and args.stage not in ("train", "clock-train", "score"))
            or (args.split and args.stage != "replay")
            or (args.reference and args.stage not in ("replay", "clock-replay", "report"))
            or (args.verify and args.stage != "report")
            or (args.json and args.stage != "summary")):
        parser.error("option unavailable for this stage")
    timer = Budget(args.minutes, start=start, allow_acceptance=args.stage in READS)
    timer.check()
    with exclusive(timer.root):
        timer.begin()
        with timer.batch():
            study = Study.open(timer)
            store = Store(study, primary_only=args.stage in ("summary", "replay"))
            if not args.json:
                print("1150 | four digits", timer.used_bytes, "| since 013", timer.since,
                      "| study", timer.new_bytes, "bytes", flush=True)
            log = Progress(timer, args.stage, quiet=args.json, minutes=args.minutes)
        text = execute(args, store, log)
        timer.check()
        log.finish()
    if args.json:
        print(text)
    else:
        print("Elapsed s", round(monotonic()-start, 3), "| batches", timer.batches,
              "| max batch s", round(timer.max_elapsed, 3), "| peak bytes", working_set_peak())


def case_main(argv, start):
    from ..codec import read_json
    from ..orders.flight import SCOPES
    from .cases import explain, selection, show
    from .enrollment import materialize
    from .protocol import ORDERS

    parser = argparse.ArgumentParser(prog="run.py replication case",
                                     description="Replay the entire paired split and explain one launch.")
    parser.add_argument("--example", help="published example, e.g. live_only or prior_1")
    parser.add_argument("--split", choices=NAMES)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--bucket", type=int, help="bucket 1 through 5")
    parser.add_argument("--index", type=int, help="zero-based position in the original bucket")
    parser.add_argument("--frame", type=int, help="checkpoint 0 through 20")
    parser.add_argument("--scope", choices=SCOPES)
    parser.add_argument("--order", choices=ORDERS, help="thrust priority for the printed paths")
    parser.add_argument("--reference", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--minutes", type=float, default=20)
    args = parser.parse_args(argv)
    address = (args.split, args.seed, args.bucket, args.index)
    custom = any(x is not None for x in (*address, args.frame, args.scope))
    if args.example == "" or (custom and (args.example is not None or None in address)):
        parser.error("choose an example or supply --split --seed --bucket --index together")
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(timer.root):
        timer.begin()
        with timer.batch():
            study = Study.open(timer)
            store = Store(study, primary_only=True)
            require(INDEX in store.data, "complete primary index required")
            expected = None
            if custom:
                target = selection(*address, 20 if args.frame is None else args.frame,
                                   args.scope or "both")
            else:
                published = read_json(timer.root / "report/replication.json")
                require(published["program"] == study.identity.hex()
                        and published["primary"]["evidence"][INDEX] == store.tags[INDEX].hex(),
                        "wrong example inventory")
                examples = published["examples"]
                name = args.example or next((k for k in ("live_only", "peer_only", "prior_1")
                                             if k in examples), None)
                require(name in examples, "unknown example, choose from " + ", ".join(examples))
                expected = examples[name]
                target = expected["selection"]
            split = target["split"]
            require(split in NAMES and target["seed"] in study.panel[split]["seeds"],
                    "student outside split")
        observed = []

        def capture(training, outcome):
            with timer.batch():
                groups = materialize(study.panel[split], "sealed")
                observed.append(explain(study, training, outcome, groups, target))

        progress = Progress(timer, "case", quiet=args.json)
        replay(store, progress, names=(split,), reference=args.reference, visitor=capture)
        case, = observed
        if expected is not None:
            if "strict_arm" in expected:
                strict = expected["strict_arm"]
                paths = case["arms"][strict]["paths"]
                require(all(p["strict"] and p["terminal"] != "soft" and p == paths["012"]
                            for p in paths.values()), "unconfirmed unique failure")
                case["strict_arm"] = strict
            require(case == expected, "published example changed")
        progress.finish()
    if args.json:
        if args.order:
            case["order"] = args.order
        print(canonical(case).decode("utf-8"))
    else:
        show(case, args.order)
        print("Verified the full split in", round(monotonic()-start, 3), "s. Max batch s",
              round(timer.max_elapsed, 3), "peak bytes", working_set_peak())
