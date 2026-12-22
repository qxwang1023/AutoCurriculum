"""Offline commands for the independent split study."""
import argparse

HELP = {
    "shortlist":"freeze three D recipes and their controls for independent selection",
    "choose":"apply the one validation ranking and bind the S analysis before training",
    "train":"run one method and one seed per recoverable batch",
    "develop":"rebuild D or V statistics from development bits only",
    "export":"write a training schedule to a new local file",
    "replay":"verify a saved schedule using the original student seed",
    "audit":"reconstruct training decisions and Q tables, reusing existing proofs",
    "lock":"bind the complete training audit before scoring",
    "score":"score the locked snapshots once, reusing each completed score file",
    "report":"regenerate offline comparison, JSON and CSV from archived records"
}


def main(argv, start, local_file):
    p=argparse.ArgumentParser(prog="python run.py multi",description=__doc__)
    commands=p.add_subparsers(dest="command",required=True)
    for phase in ("shortlist","choose"):
        c=commands.add_parser(phase,help=HELP[phase])
        c.add_argument("--minutes",type=float,default=3)
    for name in ("train","develop","export","replay","audit","lock","score","report"):
        c=commands.add_parser(name,help=HELP[name])
        c.add_argument("--run",required=True,help="three-digit run ID, e.g. 041 for confirmation")
        if name in {"train","develop","audit","lock","score","report"}:
            c.add_argument("--minutes",type=float,default=20)
        if name=="train":
            c.add_argument("--resume",action="store_true")
        if name in {"train","audit","score"}:
            c.add_argument("--max-batches",type=int,help="cap the number of new jobs in this invocation")
        if name in {"export","replay"}:
            c.add_argument("--file",required=True)
        if name=="export":
            c.add_argument("--job",required=True)
    args=p.parse_args(argv)
    if getattr(args,"max_batches",None) is not None and args.max_batches<0:
        p.error("--max-batches must be nonnegative")
    if args.command in {"shortlist","choose"}:
        from .selection import decide
        return decide(args.command,minutes=args.minutes,start=start)
    from ..batches import run_path
    run_path(args.run)
    from .runner import experiment,export_schedule,replay_schedule
    if args.command=="train":
        return experiment(args.run,minutes=args.minutes,start=start,resume=args.resume,max_batches=args.max_batches)
    if args.command=="develop":
        from .development import summarize
        return summarize(args.run,minutes=args.minutes,start=start)
    if args.command=="audit":
        from .audit import audit
        return audit(args.run,minutes=args.minutes,start=start,max_batches=args.max_batches)
    if args.command=="lock":
        from .seal import lock
        return lock(args.run,minutes=args.minutes,start=start)
    if args.command=="score":
        from .seal import score
        return score(args.run,minutes=args.minutes,start=start,max_batches=args.max_batches)
    if args.command=="report":
        from .report import build
        return build(args.run,minutes=args.minutes,start=start)
    if args.command=="export":
        print(export_schedule(args.run,args.job,local_file(args.file)),"lessons saved")
    if args.command=="replay":
        print("Replay matched",replay_schedule(args.run,local_file(args.file)))
