"""Run an optional serial check of the 032 web model or local Chromium interface."""
import argparse
import os
from pathlib import Path
from shutil import which
import subprocess
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.retention.protocol import Budget
from autocurriculum.runtime import exclusive, working_set_peak


def main():
    entries = {"page": "retention_page_check.js", "browser": "check_retention.js"}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=20)
    parser.add_argument("target", choices=entries)
    parser.add_argument("options", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    node = which("node")
    if not node:
        raise SystemExit("Optional Node runtime unavailable")
    timer = Budget(args.minutes, start=START, allow_acceptance=True)
    env = os.environ.copy()
    with exclusive(timer.root):
        timer.begin()
        with timer.batch():
            tmp = ROOT / ".work/retention-browser"
            if tmp.is_symlink() or not tmp.resolve().is_relative_to(ROOT):
                raise ValueError("unsafe temporary directory")
            tmp.mkdir(parents=True, exist_ok=True)
            for key in ("TEMP", "TMP", "TMPDIR"):
                env[key] = str(tmp)
            for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                        "NUMEXPR_NUM_THREADS", "UV_THREADPOOL_SIZE"):
                env[key] = "1"
            fallback = Path(node).resolve().parents[1] / "node_modules"
            if fallback.is_dir():
                env.setdefault("NODE_PATH", str(fallback))
            command = [node, "--single-threaded", "--v8-pool-size=1", "--max-old-space-size=384",
                       str(ROOT / "tools" / entries[args.target]), *args.options]
        left = timer.end-monotonic()
        if left < 5:
            raise SystemExit("insufficient time for a child check")
        env["AC_CHECK_SECONDS"] = str(left-4)
        cap = min(left, 145) if args.target == "browser" else left
        status = subprocess.run(command, cwd=ROOT, env=env, timeout=cap)
        timer.between()
        status.check_returncode()
    print("Node wall seconds", round(monotonic()-START, 3), "parent peak", working_set_peak())


if __name__ == "__main__":
    main()
