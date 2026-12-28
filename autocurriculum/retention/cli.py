"""Check, replay or summarize study 1149 from frozen policies."""
import argparse
from time import monotonic

from ..codec import fingerprint, read_json
from ..orders.exposure import practice
from ..orders.inputs import Panel
from ..runtime import exclusive, working_set_peak
from .protocol import Archive, Budget, LIMIT, binding, require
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
    show(summary(archive, store))


def main(argv, start):
    parser = argparse.ArgumentParser(prog="run.py retention", description=__doc__)
    parser.add_argument("stage", choices=("preflight", "replay", "summary"))
    parser.add_argument("--minutes", type=float, default=60)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--resume", action="store_true", help="reuse complete, verified split files")
    group.add_argument("--verify", action="store_true", help="recompute every split without writing")
    parser.add_argument("--max-splits", type=int, help="stop after this many computed splits")
    args = parser.parse_args(argv)
    if args.stage != "replay" and (args.resume or args.verify or args.max_splits is not None):
        parser.error("resume, verify and split limits apply to replay only")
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
