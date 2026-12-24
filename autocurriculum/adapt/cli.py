"""Registered experiments on live feedback and fuel grouping."""
import argparse

from ..runtime import exclusive
from .resources import SeriesBudget


def main(argv, start):
    p = argparse.ArgumentParser(prog="python run.py adapt", description=__doc__)
    p.add_argument("phase", choices=("register", "prepare", "develop", "train", "replay",
                                     "lock", "score", "summarize", "shortlist", "select", "report", "render",
                                     "export", "replay-course"))
    p.add_argument("run", nargs="?", help="four-digit experiment ID")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--batch", help="one registered dyad to reproduce")
    p.add_argument("--method", help="course to export, defaults to live")
    p.add_argument("--member", choices=("A", "B"), help="first or second student in a dyad")
    p.add_argument("--file", help="relative course file, defaults to exports/adapt.json")
    p.add_argument("--max-batches", type=int)
    p.add_argument("--minutes", type=float, default=20)
    a = p.parse_args(argv)
    if (a.run is None) != (a.phase in ("register", "report", "render")):
        p.error("specify one run except for register, report or render")
    if a.run and (len(a.run) != 4 or not a.run.isascii() or not a.run.isdecimal()):
        p.error("expected a four-digit run number")
    if a.max_batches is not None and (a.max_batches < 1 or a.phase not in ("develop", "train", "score")):
        p.error("limit batches only during training, development or scoring")
    if (a.phase == "replay" and not a.batch) or (a.batch and a.phase not in ("replay", "export")):
        p.error("specify --batch for replay or optionally for export")
    if a.phase in ("export", "replay-course") and a.run != "1042":
        p.error("choose the locked LH experiment 1042")
    if (a.method or a.member) and a.phase != "export":
        p.error("method and member identify an export")
    if a.file and a.phase not in ("export", "replay-course"):
        p.error("a course file is only used for export or replay-course")
    if a.resume and a.phase not in ("train", "develop"):
        p.error("--resume applies to train or develop")
    readers = ("replay", "report", "render", "summarize", "export", "replay-course")
    timer = SeriesBudget(a.minutes, start=start, allow_acceptance=a.phase in readers)
    with exclusive(timer.root):
        timer.between()
        if a.phase == "register":
            from .registration import register
            return register(timer)
        if a.phase == "render":
            from .report import render
            return render(timer)
        if a.phase == "report":
            if not (timer.root/"runs/1042/scores.json").is_file():
                raise ValueError("the confirmation panel must be complete before reporting")
            from .report import build
            return build(timer)
        if a.phase in ("shortlist", "select"):
            from .selection import shortlist, select
            return (shortlist if a.phase == "shortlist" else select)(timer, a.run)
        from .confirmation import open_trial
        from .run import develop, train, lock, score
        if a.phase == "develop":
            return develop(timer, a.run, resume=a.resume, limit=a.max_batches)
        context = open_trial(timer, a.run, create=a.phase == "prepare")
        if a.phase == "prepare":
            return context
        if a.phase in ("export", "replay-course"):
            from .course import run as course
            return course(timer, context, a)
        if a.phase == "train" and a.run == "1042":
            from .confirmation import run
            return run(timer, context, resume=a.resume, limit=a.max_batches)
        if a.phase in ("train", "replay"):
            return train(timer, context, resume=a.resume, limit=a.max_batches, replay=a.batch)
        if a.phase == "lock":
            return lock(timer, context, create=True)
        if a.phase == "score":
            return score(timer, context, limit=a.max_batches)
        if a.run == "1042":
            from .rational import collect_lh
            from .statistics import analyze
            rows, peers = collect_lh(timer, context)
            timer.between()
            result = analyze(context[1], context[4], rows, peers, timer.check)
            for name in context[1]["order"]:
                v = result["table"][name]
                print(name, f"area {v['auc']['mean']:.6f} end {v['end']['mean']:.4%}",
                      "errors", v["counts"], "avoidable burns", v["burn"])
            print("LH", result["verdict"])
            return result
        from .summaries import save
        return save(timer, context, check=True)
