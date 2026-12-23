"""Personalized feedback study and reciprocal peer schedules."""
import argparse

from ..runtime import exclusive
from .files import StudyBudget


def main(argv, start, local_file):
    parser = argparse.ArgumentParser(prog="python run.py feedback", description=__doc__)
    parser.add_argument("phase", choices=("train", "summarize", "prepare", "choose",
                                          "audit", "lock", "score", "report", "render",
                                          "export", "replay", "explain"))
    parser.add_argument("--run", default="081")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--minutes", type=float, default=20)
    parser.add_argument("--max-batches", type=int)
    parser.add_argument("--job",help="T partition, seed and method separated by hyphens")
    parser.add_argument("--step",type=int,default=40000)
    parser.add_argument("--file",default="exports/personalized.json")
    args = parser.parse_args(argv)
    if args.max_batches is not None and args.max_batches < 1:
        parser.error("--max-batches must be positive")
    phase = args.phase
    timer = StudyBudget(args.minutes, start=start, allow_acceptance=phase in
                        ("report", "render", "summarize", "export", "replay", "explain"))
    timer.between()
    with exclusive(timer.root):
        if phase in ("export","replay","explain"):
            if args.run != "081":
                raise ValueError("expected the official run 081")
            from . import replay
            if phase == "explain":
                return replay.explain(args.job,args.step,timer)
            file = local_file(args.file)
            if phase == "export":
                return replay.export(args.job,file,timer)
            return replay.reproduce(file,timer)
        if phase == "train":
            from .runner import run
            return run(args.run, timer, resume=args.resume, limit=args.max_batches)
        if phase in ("report","render") or (phase == "summarize" and args.run == "081"):
            if args.run != "081":
                raise ValueError("expected the official run 081")
            from .report import build,render
            return render(timer) if phase == "render" else build(timer,html=phase=="report")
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
