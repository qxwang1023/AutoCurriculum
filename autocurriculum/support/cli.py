"""Check whether a student learns a definite action, with paid practice matched."""
import argparse

from ..adapt.resources import SeriesBudget
from ..runtime import exclusive


def main(argv, start):
    p = argparse.ArgumentParser(prog="python run.py support", description=__doc__)
    p.add_argument("phase", choices=("register", "prepare", "develop", "shortlist", "select",
                                     "train", "replay", "lock", "score", "summarize", "report",
                                     "export", "replay-course", "explain"))
    p.add_argument("run", nargs="?", help="four-digit run ID")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--max-batches", type=int)
    p.add_argument("--batch", help="one registered dyad to replay")
    p.add_argument("--minutes", type=float, default=20)
    p.add_argument("--file", help="relative path for a course")
    p.add_argument("--method", help="teacher to export")
    p.add_argument("--member", choices=("A", "B"))
    a = p.parse_args(argv)
    if (a.run is None) != (a.phase in ("register", "report")):
        p.error("supply a run ID except with register or report")
    if a.run and (len(a.run) != 4 or not a.run.isascii() or not a.run.isdecimal()):
        p.error("expected a four-digit run ID")
    if a.resume and a.phase not in ("train", "develop"):
        p.error("resume is for training or development")
    if a.max_batches is not None and (a.max_batches < 1 or a.phase not in ("train", "develop", "score")):
        p.error("use a positive limit for train, develop or score")
    if (a.batch and a.phase not in ("replay", "export")) or (not a.batch and a.phase == "replay"):
        p.error("specify --batch for replay or optionally export")
    if a.file and a.phase not in ("export", "replay-course") or (a.method or a.member) and a.phase != "export":
        p.error("course options require a course command")
    readers = {"replay", "summarize", "report", "export", "replay-course"}
    timer = SeriesBudget(a.minutes, start=start, allow_acceptance=a.phase in readers)
    with exclusive(timer.root):
        timer.between()
        if a.phase == "register":
            from .registry import register
            return register(timer)
        if a.phase == "report":
            from .report import build
            return build(timer)
        if a.phase in ("shortlist", "select"):
            from .ranking import shortlist, select
            return (shortlist if a.phase == "shortlist" else select)(timer, a.run)
        from .design import prepare
        from .workflow import train, lock, score
        context = prepare(timer, a.run, create=a.phase in ("prepare", "develop"))
        if a.phase == "prepare":
            return context
        if a.phase in ("export", "replay-course"):
            from .course import process
            return process(timer, context, a)
        if a.phase == "explain":
            from .lesson import explain
            return explain(timer, context)
        if a.phase == "lock":
            return lock(timer, context, create=True)
        if a.phase == "score":
            return score(timer, context, limit=a.max_batches)
        if a.phase in ("train", "develop", "replay"):
            if a.phase != "replay" and (a.phase == "develop") == context.sealed:
                raise ValueError("use train for confirmation and develop for discovery or validation")
            n = train(timer, context, resume=a.resume, limit=a.max_batches, replay=a.batch)
            if a.phase != "develop" or n < len(context.meta["jobs"]):
                return n
            lock(timer, context, create=True)
        if context.sealed:
            from .inference import analyze
            return analyze(timer, context)
        from .results import summarize
        return summarize(timer, context, create=a.phase == "develop")
