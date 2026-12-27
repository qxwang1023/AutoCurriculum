"""Offline execution-order reanalysis of the existing SH and SC students."""
import argparse
from collections import Counter
from fractions import Fraction
import json
from time import monotonic
import zlib

from ..codec import canonical
from ..runtime import exclusive, working_set_peak
from ..support.registry import CHALLENGE
from .baseline import audit_split, physical_control
from .budget import ReplayBudget
from .evidence import Series, run_series
from .flight import ORDERS, SCOPES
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


def replayed(timer, sources, create=False):
    keys = [key for panel in sources.values() for key in panel.splits]
    return Series(timer, "replay", ["divergence", "replay"], keys, create=create)


def uniform_series(timer, sources, create=False):
    keys = [key for panel in sources.values() for key in panel.splits]
    return Series(timer, "uniform", ["divergence", "replay", "paired", "uniform"], keys, create=create)


def stochastic(timer, sources, replay, args):
    from .analysis import MODULES
    from .uniform import uniform_split
    with timer.batch():
        ready(Series(timer, "analyze", MODULES, ["SH-SC"]))
    if args.stage == "uniform-pilot":
        for panel in sources.values():
            with timer.batch():
                split = next(iter(panel.splits))
                begin = monotonic()
                result = uniform_split(panel, split, replay.read(split), pilot=True)
                elapsed = monotonic()-begin
                print(split, "uniform pilot only", round(elapsed, 2), "s/pair",
                      round(elapsed * len(panel.jobs[split]), 2), "s/partition estimate",
                      round(elapsed * len(panel.ctx.meta["jobs"]), 2), "s/panel estimate",
                      len(zlib.compress(canonical(result), 9)), "compressed bytes/pair",
                      max(r["peak_nodes"] for r in result["arms"].values()), "max states")
        return
    with timer.batch():
        series = uniform_series(timer, sources, create=not args.verify)
    return run_series(timer, series, lambda key: uniform_split(sources[key[:2]], key, replay.read(key)),
                      resume=args.resume, verify=args.verify, limit=args.max_batches)


def ready(series):
    if not series.closed:
        raise ValueError("finish the " + series.name + " pass first")


def replay_pilot(timer, sources, sample):
    from .replay import replay_split
    for name, source in sources.items():
        split = next(iter(source.splits))
        coverage = set()

        def visit(arm, event):
            # One path is enough to establish that the alternative suffix runs.
            if event[2] == 1 and event[3] == [15, -4, 8]:
                coverage.add(arm)

        with timer.batch():
            t = monotonic()
            item = replay_split(source, split, sample, pilot=True, emit=visit)
            elapsed = monotonic() - t
            if name == "SC" and not coverage:
                raise ValueError("no new path exercised in the designated pilot")
            estimate = elapsed * len(source.jobs[split])
            print(name, "pilot only", source.jobs[split][0], round(elapsed, 3),
                  "s/pair", round(estimate, 3), "s/partition estimate",
                  round(estimate * len(source.splits), 2), "s/panel estimate",
                  len(zlib.compress(canonical(item), 9)), "compressed bytes/pair",
                  "all queries available", flush=True)


def show_case(timer, sources, args):
    from .divergence import case
    from .replay import locate
    with timer.batch():
        panel = sources[args.split[:2]]
        starts = panel.starts(args.split)
        origin = tuple(args.origin)
        if panel.name == "SC" and origin not in CHALLENGE:
            raise ValueError("choose either designated SC launch")
        bucket = next((b for b, pool in enumerate(starts) if origin in pool), None)
        if bucket is None:
            raise ValueError("not a held-out origin in this split")
        policy = locate(panel, args.split, args.arm, args.seed, args.frame)
        data = dict(split=args.split, seed=args.seed, arm=args.arm, origin=origin,
                    bucket=bucket + 1, index=starts[bucket].index(origin), steps=args.frame * 2000,
                    scope=args.scope, order=args.order, **case(policy, origin, args.scope, args.order))
        print(json.dumps(data, indent=2))


def analysis_pass(timer, sources, audit, replay, *, create=False):
    from .analysis import MODULES, analyze, receipt
    with timer.batch():
        series = Series(timer, "analyze", MODULES, ["SH-SC"], create=create)
        if not create:
            ready(series)
    data = analyze(timer, sources, audit, replay)
    with timer.batch():
        expected = receipt(data)
        series.compute("SH-SC", lambda: expected, verify=not create or series.paths["SH-SC"].exists())
        if not series.closed:
            series.close()
    return data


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
    with timer.batch():
        audit = audited(timer, sources)
        ready(audit)
    if args.stage in ("replay-pilot", "replay"):
        from .replay import audit_positions, replay_split
        sample = audit_positions(registration(timer.root))
        if args.stage == "replay-pilot":
            return replay_pilot(timer, sources, sample)
        with timer.batch():
            series = replayed(timer, sources, create=not args.verify)
        return run_series(timer, series, lambda key: replay_split(sources[key[:2]], key, sample),
                          resume=args.resume, verify=args.verify, limit=args.max_batches)
    with timer.batch():
        series = replayed(timer, sources)
        ready(series)
    if args.stage == "case":
        return show_case(timer, sources, args)
    if args.stage in ("uniform-pilot", "uniform"):
        return stochastic(timer, sources, series, args)
    if args.stage == "analyze":
        from .analysis import display
        result = analysis_pass(timer, sources, audit, series, create=not args.verify)
        return display(result)
    raise ValueError("unsupported replay phase")


def main(argv, start):
    parser = argparse.ArgumentParser(prog="python run.py orders", description=__doc__)
    parser.add_argument("stage", choices=("pilot", "audit", "replay-pilot", "replay", "analyze",
                                          "uniform-pilot", "uniform", "case"))
    parser.add_argument("--minutes", type=float, default=20)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true", help="verify completed units and continue")
    mode.add_argument("--verify", action="store_true", help="recompute each unit without changing evidence")
    parser.add_argument("--max-batches", type=int, help="maximum new units to save")
    parser.add_argument("--split", help="SH01 to SH36 or SC01 to SC16")
    parser.add_argument("--arm", choices=("live", "peer", "clock", "prior", "joint"))
    parser.add_argument("--seed", type=int)
    parser.add_argument("--origin", type=int, nargs=3, metavar=("HEIGHT", "SPEED", "FUEL"))
    parser.add_argument("--frame", type=int, default=20, choices=range(21))
    parser.add_argument("--scope", choices=SCOPES, default="both")
    parser.add_argument("--order", choices=ORDERS, default="012")
    args = parser.parse_args(argv)
    if args.max_batches is not None and (args.max_batches <= 0 or args.verify):
        parser.error("use a positive limit for new units only")
    if args.stage not in ("audit", "replay", "analyze", "uniform") and (args.resume or args.verify or args.max_batches):
        parser.error("this phase writes no evidence")
    if args.stage == "analyze" and (args.max_batches or args.resume):
        parser.error("analyze uses complete panels only, omit --max-batches and --resume")
    selectors = (args.split, args.seed, args.arm, args.origin)
    if args.stage == "case":
        if not all(selectors) or args.split[:2] not in ("SH", "SC"):
            parser.error("case requires --split, --seed, --arm and --origin H V F")
    elif any(x is not None for x in selectors) or args.scope != "both" or args.order != "012" or args.frame != 20:
        parser.error("per-flight options are for case only")
    timer = ReplayBudget(args.minutes, start=start, allow_acceptance=args.verify or args.stage == "case")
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
