"""Personalized feedback study and reciprocal peer schedules."""
import argparse

from ..runtime import exclusive
from .files import StudyBudget


def main(argv, start, local_file):
    parser = argparse.ArgumentParser(prog="python run.py feedback", description=__doc__)
    parser.add_argument("phase", choices=("train", "summarize", "prepare", "choose",
                                          "audit", "lock", "score"))
    parser.add_argument("--run", default="081")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--minutes", type=float, default=20)
    parser.add_argument("--max-batches", type=int)
    args = parser.parse_args(argv)
    if args.max_batches is not None and args.max_batches < 1:
        parser.error("--max-batches must be positive")
    phase = args.phase
    timer = StudyBudget(args.minutes, start=start, allow_acceptance=phase in
                        ("report", "summarize", "export", "replay"))
    timer.between()
    with exclusive(timer.root):
        if phase == "train":
            from .runner import run
            return run(args.run, timer, resume=args.resume, limit=args.max_batches)
        if phase == "summarize":
            from .develop import save
            return save(args.run, timer)
        if phase in ("prepare", "choose"):
            from .select import prepare, choose
            return (prepare if phase == "prepare" else choose)(args.run, timer)
        if phase in ("audit", "lock", "score"):
            from .seal import run
            return run(phase, args.run, timer, args.max_batches)
        raise ValueError("phase unavailable at this milestone")
