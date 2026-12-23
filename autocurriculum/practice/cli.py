"""Run the additional coverage and fuel study locally from 082."""
import argparse

from ..runtime import exclusive
from ..feedback.files import StudyBudget


def main(argv,start,local_file):
    parser=argparse.ArgumentParser(description=__doc__,prog="python run.py practice")
    parser.add_argument("phase",choices=("register",))
    parser.add_argument("--minutes",type=float,default=20)
    args=parser.parse_args(argv)
    timer=StudyBudget(args.minutes,start=start)
    timer.between()
    with exclusive(timer.root):
        if args.phase=="register":
            from .registration import register
            return register(timer)
