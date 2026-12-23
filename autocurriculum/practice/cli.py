"""Run the additional coverage and fuel study locally from 082."""
import argparse

from ..runtime import exclusive
from ..feedback.files import StudyBudget


def main(argv,start,local_file):
    parser=argparse.ArgumentParser(description=__doc__,prog="python run.py practice")
    parser.add_argument("phase",choices=("register","train","regenerate","summarize","prepare","choose",
                                         "audit","lock","score","explain","export","replay","report","render"))
    parser.add_argument("--run")
    parser.add_argument("--job",help="R partition, seed and method separated by hyphens")
    parser.add_argument("--step",type=int,default=40000)
    parser.add_argument("--file",default="exports/practice.json")
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--batch")
    parser.add_argument("--max-batches",type=int)
    parser.add_argument("--minutes",type=float,default=20)
    args=parser.parse_args(argv)
    archive=("explain","export","replay","report","render")
    if args.run is None:
        args.run="121" if args.phase in archive else "083"
    if args.max_batches is not None and args.max_batches<1:
        parser.error("positive batch limit required")
    if not args.run.isascii() or not args.run.isdigit() or len(args.run)!=3:
        parser.error("three digit run required")
    if args.phase=="regenerate" and not args.batch:
        parser.error("--batch required")
    is_development=args.run!="121"
    if is_development and args.phase in ("audit","lock","score",*archive):
        parser.error("the confirmation run requires --run 121")
    timer=StudyBudget(args.minutes,start=start,
                      allow_acceptance=args.phase in ("regenerate","summarize",*archive))
    timer.between()
    with exclusive(timer.root):
        if args.phase in ("report","render") or (args.phase=="summarize" and not is_development):
            from .report import build,render
            return render(timer) if args.phase=="render" else build(timer,html=args.phase=="report")
        if args.phase in archive:
            from . import replay
            if args.phase=="explain":
                return replay.explain(args.job,args.step,timer)
            dest=local_file(args.file)
            if args.phase=="export":
                return replay.export(args.job,dest,timer)
            return replay.reproduce(dest,timer)
        if args.phase=="register":
            from .registration import register
            return register(timer)
        if not is_development and args.phase in ("train","audit","lock","score"):
            from .confirm import run
            return run(args.phase,timer,limit=args.max_batches,resume=args.resume)
        if args.phase in ("train","regenerate"):
            from .compact import run
            return run(args.run,timer,resume=args.resume,limit=args.max_batches,
                       replay=args.batch if args.phase=="regenerate" else None)
        from . import selection
        return getattr(selection,args.phase)(args.run,timer)
