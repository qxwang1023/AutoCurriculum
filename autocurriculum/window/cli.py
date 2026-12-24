"""Measure the contribution of feedback after an identical early curriculum."""
import argparse

from ..adapt.resources import SeriesBudget
from ..runtime import exclusive
from .registration import register, setup


def display(view):
    print("W supplementary paired differences after step", view["switch"], flush=True)
    for label, results in view["effects"].items():
        for metric, result in results.items():
            print(label, metric, f"{result['mean']:+.7f}", "95%",
                  f"[{result['low']:+.7f}, {result['high']:+.7f}]",
                  "signs", result["positive"], result["ties"], result["negative"], flush=True)
    print("W exposure gates", {k: r["adequate"] for k, r in view["match"].items()})
    print("W suffix gates", {k: r["suffix_gate"] for k, r in view["match"].items()})


def main(argv, start):
    p = argparse.ArgumentParser(prog="python run.py window", description=__doc__)
    p.add_argument("phase", choices=("register", "prepare", "train", "replay", "lock", "score", "summarize"))
    p.add_argument("--minutes", type=float, default=20)
    p.add_argument("--batch", help="one enrolled training dyad to reproduce")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--max-batches", type=int)
    args = p.parse_args(argv)
    if bool(args.batch) != (args.phase == "replay"):
        p.error("--batch is required only for replay")
    if args.max_batches is not None and (args.max_batches < 1 or args.phase not in ("train", "score")):
        p.error("positive batch limit allowed only for train or score")
    if args.resume and args.phase != "train":
        p.error("--resume applies only to training")
    timer = SeriesBudget(args.minutes, start=start, allow_acceptance=args.phase in ("summarize", "replay"))
    with exclusive(timer.root):
        timer.between()
        if args.phase == "register":
            return register(timer)
        context = setup(timer, create=args.phase == "prepare")
        if args.phase == "prepare":
            return context
        from .workflow import train, lock, score
        if args.phase in ("train", "replay"):
            return train(timer, context, resume=args.resume, limit=args.max_batches, replay=args.batch)
        if args.phase == "lock":
            return lock(timer, context, create=True)
        if args.phase == "score":
            return score(timer, context, limit=args.max_batches)
        from .analysis import analyze
        view = analyze(timer, context)[0]
        display(view)
        return view
