"""Offline entry point. All paths are relative to this checkout."""
import os

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def main():
    os.chdir(ROOT)
    print(f"Python {sys.version.split()[0]} {sys.executable} | data=synthetic/offline | CPU threads=1", flush=True)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="cmd", required=True)
    subs.add_parser("demo", help="train and replay one tiny example")
    subs.add_parser("smoke", help="check arithmetic and task separation")
    args = parser.parse_args()
    from autocurriculum import example
    getattr(example, args.cmd)()


if __name__ == "__main__":
    main()
