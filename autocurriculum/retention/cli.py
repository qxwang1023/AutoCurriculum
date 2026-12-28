"""Check, replay or summarize study 1149 from frozen policies."""
import argparse
from time import monotonic

from ..codec import canonical, fingerprint, hash_file, read_json
from ..orders.exposure import practice
from ..orders.flight import ORDERS, SCOPES
from ..orders.inputs import Panel
from ..runtime import exclusive, working_set_peak
from .protocol import Archive, Budget, LIMIT, SC, SH, binding, require
from .statistics import summary
from .storage import MODULES, Store, max_bytes, run


def sources(timer):
    data = {}
    for name in ("SH", "SC"):
        with timer.batch():
            data[name] = Panel(timer, name)
    return data


def preflight(archive, panels):
    """Check the old practice gate and bound the new experiment before placing files."""
    timer = archive.timer
    with timer.batch():
        require(max_bytes() <= LIMIT, "evidence allocation")
        prior = read_json(archive.output("orders.json"))["analysis"]
        print("Core fingerprint", fingerprint(binding(archive, MODULES)))
        print("Maximum including one extra temporary file", max_bytes(), "of", LIMIT, "bytes")
    actual = practice(panels["SH"])
    with timer.batch():
        require(actual == prior["practice"], "historical practice accounting changed")
        for name in ("live-peer", "live-clock"):
            row = actual[name]
            print("031", name, "practice", row["adequate"], "matched", row["matched_splits"], "/36")
        print("Verified input manifests and original practice checks. No study files written.")


def show(data):
    def pct(x, n):
        return f"{100*x/n:+.6f}"
    p = data["primary"]
    n = p["denominator"]
    print("SH 40,000 steps | 1127 minus peer on 089 | same-start all six")
    print(f"Live {100*p['a']/n:.6f}% | peer {100*p['b']/n:.6f}%")
    print("Primary gap pp", pct(p["delta"], n), "95% interval",
          [pct(x, n) for x in p["interval"]], "W/T/L", p["signs"], p["decision"])
    print("031 arm minima %", [round(100*x/n, 6) for x in data["margins"][-1]["minima"][:2]],
          "| smallest same-order gap pp", pct(data["margins"][-1]["min_paired"], n))
    for name, area in data["areas"].items():
        print("Exploratory normalized area", name, "pp", pct(area["delta"], area["denominator"]),
              "W/T/L", area["signs"])
    for name, item in data["events"].items():
        print(name, "launches", {key: row["total"] for key, row in item.items()})
    print("SC separate map check | 96 per arm | both starts all orders",
          {k: v for k, v in data["sc"]["curves"][-1].items() if k.endswith("_both")})
    print("Summary SHA-256", fingerprint(data))


def execute(args, timer):
    with timer.batch():
        archive = Archive(timer)
    if args.stage == "preflight":
        return preflight(archive, sources(timer))
    with timer.batch():
        store = Store(archive, create=args.stage == "replay" and not args.verify)
    if args.stage == "replay":
        return run(archive, store, sources(timer), resume=args.resume,
                   verify=args.verify, limit=args.max_splits)
    if args.stage == "report":
        from .report import build
        return build(archive, store, verify=args.verify)
    show(summary(archive, store))


def example(archive, store, name):
    timer = archive.timer
    with timer.batch():
        folder = timer.root / "report"
        index = read_json(folder / "retention_index.json")
        path = folder / "retention.json"
        require(index["study"] == "1149" and
                index["outputs"][path.name]["sha256"] == hash_file(path), "stale examples")
        data = read_json(path)
        require(data["summary"]["evidence"] == store.summary() and
                fingerprint(data["diagnostics"]) == data["digests"]["diagnostics"],
                "examples and study disagree")
        detail = data["diagnostics"]
        require(name in detail["examples"], "choose an example from " + ", ".join(detail["examples"]))
        return detail["examples"][name], detail["case_checks"][name]["sha256"]


def case_main(argv, start):
    from .cases import describe, explain
    parser = argparse.ArgumentParser(prog="run.py retention case",
                                     description="Replay one matched pair at an enrolled address.")
    parser.add_argument("--example", help="named example in retention.json (default help)")
    parser.add_argument("--split", choices=SH+SC)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--bucket", type=int, help="1 through 5")
    parser.add_argument("--index", type=int, help="original zero-based index within the bucket")
    parser.add_argument("--frame", type=int, help="checkpoint index 0 through 20")
    parser.add_argument("--arm", choices=("live", "peer", "clock", "joint"))
    parser.add_argument("--vs", choices=("peer", "clock", "joint"))
    parser.add_argument("--scope", choices=SCOPES)
    parser.add_argument("--order", choices=ORDERS)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--json", action="store_true", help="emit the same JSON object as the viewer")
    args = parser.parse_args(argv)
    custom = any(v is not None for k, v in vars(args).items() if k not in ("example", "minutes", "json"))
    if (args.example == "" or
            custom and (args.example is not None or None in (args.split, args.seed, args.bucket, args.index))):
        parser.error("choose one example or supply --split --seed --bucket --index together")
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(timer.root):
        timer.begin()
        with timer.batch():
            archive = Archive(timer)
            store = Store(archive)
            require(store.closed, "unsealed series")
        if custom:
            address = dict(split=args.split, seed=args.seed, b=args.bucket, i=args.index,
                           frame=20 if args.frame is None else args.frame, arm=args.arm or "live",
                           vs=args.vs, scope=args.scope or "both", order=args.order or "210")
            digest = None
        else:
            address, digest = example(archive, store, args.example or "help")
        with timer.batch():
            case = explain(archive, address)
            require(digest is None or digest == fingerprint(case), "example no longer matches report")
            text = canonical(case).decode("utf-8") if args.json else None
    # An interrupted or over-budget batch must not leave a plausible case on stdout.
    if args.json:
        print(text)
    else:
        describe(case)


def main(argv, start):
    if argv[:1] == ["case"]:
        return case_main(argv[1:], start)
    parser = argparse.ArgumentParser(prog="run.py retention", description=__doc__)
    parser.add_argument("stage", choices=("preflight", "replay", "summary", "case", "report"))
    parser.add_argument("--minutes", type=float, help="total wall allowance (report 160, others 60)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--resume", action="store_true", help="reuse complete, verified split files")
    group.add_argument("--verify", action="store_true", help="recompute all evidence or reports read-only")
    parser.add_argument("--max-splits", type=int, help="stop after this many computed splits")
    args = parser.parse_args(argv)
    if args.minutes is None:
        if args.stage == "report":
            from .evidence import REPORT_MINUTES
            args.minutes = REPORT_MINUTES
        else:
            args.minutes = 60
    if args.stage != "replay" and (args.resume or args.max_splits is not None):
        parser.error("resume and split limits apply to replay only")
    if args.verify and args.stage not in ("replay", "report"):
        parser.error("verify supports replay and report")
    if args.max_splits is not None and not 1 <= args.max_splits <= 52:
        parser.error("expected a split limit from 1 to 52")
    timer = Budget(args.minutes, start=start, allow_acceptance=args.verify or args.stage != "replay")
    with exclusive(timer.root):
        try:
            timer.begin()
            print("1149 | four digits", timer.used_bytes, "| since 013", timer.since,
                  "| study", timer.new_bytes, "bytes", flush=True)
            return execute(args, timer)
        finally:
            print("Elapsed s", round(monotonic() - start, 3), "| batches", timer.batches,
                  "| max batch s", round(timer.max_elapsed, 3), "| peak bytes", working_set_peak(),
                  flush=True)
