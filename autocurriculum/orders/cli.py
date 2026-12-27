"""Offline execution-order reanalysis of the existing SH and SC students."""
import argparse
from collections import Counter
from fractions import Fraction
from time import monotonic

from ..runtime import exclusive, working_set_peak
from .baseline import audit_split, physical_control
from .budget import ReplayBudget
from .evidence import Series, run_series
from .inputs import Panel, registration


def panels(timer):
    result = {}
    for name in ("SC", "SH"):
        with timer.batch():
            result[name] = Panel(timer, name)
    return result


def pilot(timer, sources):
    """Timing parities only. No persisted scientific observation."""
    with timer.batch():
        print("Physical witnesses at 14 and 15", physical_control(), flush=True)
    for name, source in sources.items():
        split = next(iter(source.splits))
        with timer.batch():
            t = monotonic()
            item = audit_split(source, split, pilot=True)
            elapsed = monotonic() - t
            counts = sum((Counter(r) for r in item["stats"].values()), Counter())
            print(name, "audit timing only", source.jobs[split][0], counts["members"], "policies",
                  counts["frames"], "frames", counts["starts"], "flights",
                  round(elapsed, 3), "s/pair", round(len(source.jobs[split]) * elapsed, 3),
                  "s/partition estimate", round(len(source.ctx.meta["jobs"]) * elapsed, 2),
                  "s/panel estimate", flush=True)


def audit_totals(timer, series):
    stats = {}
    hits = {}
    with timer.batch():
        plan = registration(timer.root)
        for split, item in series.all():
            for arm, record in item["stats"].items():
                key = (split[:2], arm)
                stats.setdefault(key, Counter()).update(record)
                hits[key] = [x + y for x, y in zip(hits.get(key, [0]*5), item["hits"][arm], strict=True)]
        for (panel, arm), n in hits.items():
            counts = stats[panel, arm]
            pop = counts["members"]
            if pop != (720 if panel == "SH" else 96) or counts["starts"] != 355 * pop:
                raise ValueError("incomplete audit")
            macro = sum(Fraction(k, w * 5 * pop) for k, w in zip(n, plan["starts"], strict=True))
            print(panel, arm, pop, n, f"{float(macro):.8%}", flush=True)
        for arm, expected in (("live", [96, 74, 74, 74, 74]), ("joint", [96, 95, 95, 1, 25])):
            data = stats["SC", arm]
            observed = [data[k] for k in ("h14", "h15", "double", "firm", "control")]
            print("SC", arm, "h14, h15, double, firm double, local", observed)
            if observed != expected:
                raise ValueError(f"SC {arm} control failed. Inspect keys and trajectories.")
        if stats["SC", "joint"]["h15_hit_empty"] != 70:
            raise ValueError("SC empty successes differ")
        total = sum(stats.values(), Counter())
        for key in ("members", "frames", "rows", "starts", "moves", "strict", "strict_miss", "paid"):
            print(key, total[key])
        if total["paid"] != 249_600_000 or total["frames"] != 131_040:
            raise ValueError("historical accounting mismatch")


def audited(timer, sources, create=False):
    keys = [key for panel in sources.values() for key in panel.splits]
    return Series(timer, "audit", ["baseline"], keys, create=create)


def run(args, timer):
    sources = panels(timer)
    if args.stage == "pilot":
        return pilot(timer, sources)
    if args.stage == "audit":
        with timer.batch():
            print("Physical witnesses at 14 and 15", physical_control())
            series = audited(timer, sources, create=not args.verify)
        result = run_series(timer, series, lambda key: audit_split(sources[key[:2]], key),
                            resume=args.resume, verify=args.verify, limit=args.max_batches)
        if result is not None:
            audit_totals(timer, series)
        return result


def main(argv, start):
    parser = argparse.ArgumentParser(prog="python run.py orders", description=__doc__)
    parser.add_argument("stage", choices=("pilot", "audit"))
    parser.add_argument("--minutes", type=float, default=20)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true", help="verify completed units and continue")
    mode.add_argument("--verify", action="store_true", help="recompute each unit without changing evidence")
    parser.add_argument("--max-batches", type=int, help="maximum new units to save")
    args = parser.parse_args(argv)
    if args.max_batches is not None and (args.max_batches <= 0 or args.verify):
        parser.error("use a positive limit for new units only")
    if args.stage == "pilot" and (args.resume or args.verify or args.max_batches):
        parser.error("pilot writes no evidence")
    timer = ReplayBudget(args.minutes, start=start, allow_acceptance=args.verify)
    with exclusive(timer.root):
        try:
            timer.begin()
            print("Replay 1148 | four digits", timer.used_bytes, "| since 013", timer.since,
                  "| setup s", round(monotonic() - start, 3), flush=True)
            return run(args, timer)
        finally:
            print("Elapsed s", round(monotonic() - start, 3), "| completed batches", timer.batches,
                  "| max batch s", round(timer.max_elapsed, 3), "| peak bytes", working_set_peak(),
                  flush=True)
