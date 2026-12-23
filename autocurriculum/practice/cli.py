"""Run the additional coverage and fuel study locally from 082."""
import argparse

from ..runtime import exclusive
from ..feedback.files import StudyBudget


def main(argv,start,local_file):
    parser=argparse.ArgumentParser(description=__doc__,prog="python run.py practice")
    parser.add_argument("phase",choices=("register","train","regenerate","summarize","prepare","choose",
                                         "audit","lock","score"))
    parser.add_argument("--run",default="083")
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--batch")
    parser.add_argument("--max-batches",type=int)
    parser.add_argument("--minutes",type=float,default=20)
    args=parser.parse_args(argv)
    if args.max_batches is not None and args.max_batches<1:
        parser.error("positive batch limit required")
    if not args.run.isascii() or not args.run.isdigit() or len(args.run)!=3:
        parser.error("three digit run required")
    if args.phase=="regenerate" and not args.batch:
        parser.error("--batch required")
    is_development=args.run!="121"
    if is_development and args.phase in ("audit","lock","score"):
        parser.error("the confirmation run requires --run 121")
    timer=StudyBudget(args.minutes,start=start,allow_acceptance=args.phase=="regenerate")
    timer.between()
    with exclusive(timer.root):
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
