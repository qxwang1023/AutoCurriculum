"""Optional local Node arithmetic and offline page checks. No downloads."""
from argparse import ArgumentParser
import os
from pathlib import Path
from shutil import which
import subprocess
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.replication.protocol import Budget
from autocurriculum.runtime import Pause, exclusive, working_set_peak


def command(target):
    node = which("node")
    if not node:
        raise SystemExit("Optional Node runtime unavailable")
    return [node, "--single-threaded", "--v8-pool-size=1", "--max-old-space-size=384",
            str(ROOT / "tools" / target)]


def environment(timeout):
    env = os.environ.copy()
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "UV_THREADPOOL_SIZE"):
        env[var] = "1"
    env["AC_CHECK_SECONDS"] = str(timeout)
    env.pop("NODE_OPTIONS", None)
    return env


def main():
    entries = {"math": "replication_math_check.js"}
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("target", choices=entries)
    args, options = parser.parse_known_args()
    timer = Budget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(timer.root):
        timer.begin()
        with timer.batch():
            program = command(entries[args.target])
            left = min(timer.end-monotonic()-1, 142)
            if left <= 1:
                raise Pause("insufficient time for Node check")
            env = environment(left-1)
            status = subprocess.run([*program, *options], env=env, cwd=ROOT, timeout=left,
                                    capture_output=True, encoding="utf8", errors="replace",
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            print(status.stdout, end="", flush=True)
            if status.stderr:
                print(status.stderr, end="", file=sys.stderr, flush=True)
            timer.check()
            status.check_returncode()
    print("Wall seconds", round(monotonic()-START, 3), "parent peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as problem:
        print(problem, file=sys.stderr)
        raise SystemExit(75)
