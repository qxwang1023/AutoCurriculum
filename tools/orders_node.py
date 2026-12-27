"""Optional checks with an existing Node and (only for browser) Playwright.

The parent holds the same project lock as the Python readers. It waits for
one worker. The worker checks the stop signal at each bounded step.
"""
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

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive


SCRIPTS = {"engine": "tests/orders_engine.js", "page": "tools/orders_page_check.js",
           "browser": "tools/check_orders.js", "physics": "tools/orders_physics.js"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=30)
    p.add_argument("target", choices=SCRIPTS)
    p.add_argument("options", nargs=argparse.REMAINDER)
    args = p.parse_args()
    binary = which("node")
    if not binary:
        raise SystemExit("Optional Node runtime unavailable")
    env = os.environ.copy()
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                "UV_THREADPOOL_SIZE"):
        env[key] = "1"
    fallback = Path(binary).resolve().parents[1] / "node_modules"
    if fallback.is_dir():
        env.setdefault("NODE_PATH", str(fallback))
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    command = [binary, "--single-threaded", "--v8-pool-size=1", "--max-old-space-size=512",
               str(ROOT / SCRIPTS[args.target]), *args.options]
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            tmp = ROOT / ".work" / "orders-browser"
            if not tmp.resolve().is_relative_to(ROOT):
                raise ValueError("unsafe temporary directory")
            tmp.mkdir(parents=True, exist_ok=True)
            for key in ("TEMP", "TMP", "TMPDIR"):
                env[key] = str(tmp)
        remaining = timer.end - monotonic()
        env["AC_CHECK_SECONDS"] = str(max(0, remaining-4))
        if remaining <= 5:
            raise SystemExit("insufficient time for a child check")
        timer.check()
        timeout = min(145, remaining) if args.target == "browser" else remaining
        status = subprocess.run(command, cwd=ROOT, env=env, timeout=timeout)
        timer.between()  # Child counted and guarded its own individual dyad batches.
        status.check_returncode()
    print("Optional Node check elapsed", round(monotonic()-START, 3))


if __name__ == "__main__":
    main()
