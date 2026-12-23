"""Precision replication with 32 seeds per Z partition."""
import argparse

from ..feedback.files import StudyBudget
from ..runtime import exclusive


def main(argv,start):
    p=argparse.ArgumentParser(prog="python run.py precision",description=__doc__)
    p.add_argument("phase",choices=("register","prepare","train","lock","score","report","replay","render"))
    p.add_argument("--minutes",type=float,default=20)
    p.add_argument("--max-batches",type=int)
    p.add_argument("--batch",help="one dyad key, for replay")
    p.add_argument("--resume",action="store_true")
    a=p.parse_args(argv)
    if a.max_batches is not None and (a.max_batches<1 or a.phase not in ("train","score")):
        p.error("a batch limit must be positive and is only for training and scoring")
    if bool(a.batch)!=(a.phase=="replay"):
        p.error("specify --batch only for replay")
    timer=StudyBudget(a.minutes,start=start,allow_acceptance=a.phase in ("report","replay","render"))
    timer.between()
    with exclusive(timer.root):
        if a.phase=="register":
            from .registration import register
            return register(timer)
        if a.phase=="report":
            from .report import build
            return build(timer)
        if a.phase=="render":
            from .report import render
            return render(timer)
        from .run import prepare, train, lock, score
        if a.phase=="prepare":
            return prepare(timer,create=True)
        if a.phase in ("train","replay"):
            return train(timer,resume=a.resume,limit=a.max_batches,replay=a.batch)
        if a.phase=="lock":
            return lock(timer,create=True)
        return score(timer,limit=a.max_batches)
