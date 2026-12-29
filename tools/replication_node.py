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

from autocurriculum.replication.protocol import Budget, plain
from autocurriculum.replication.visited import read_batch
from autocurriculum.runtime import Pause, exclusive, working_set_peak


def packet_batch(timer, label, steps, read):
    """Retry an expired blocking pipe only after subprocess.run has reaped its child.

    The caller must keep all changes local until this returns. A nonzero
    status, invalid output, STOP, exhausted wall budget or memory guard
    remains fatal to the check. No release file or browser action is retried.
    """
    def attempt():
        try:
            return read()
        except subprocess.TimeoutExpired as exc:
            timer.check()
            raise Pause("batch time limit reached") from exc

    return read_batch(timer, label, steps, attempt)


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


def verify_draws(actual, timer):
    """Independent serialization for mixed draws across the full menu-size range."""
    from hashlib import sha256
    from random import Random
    from struct import Struct
    from autocurriculum.codec import read_json
    from autocurriculum.replication.enrollment import ROSTER, require
    from autocurriculum.training import stream

    result = sha256()
    word = Struct(">I").pack
    real = Struct(">d").pack
    sample = Struct(">24H").pack
    seeds = read_json(timer.root / ROSTER)["pilot"]["seeds"]
    for seed in (0, 1, 2**32-1, 2**32, *seeds):
        timer.check()
        direct = Random(seed)
        for i in range(2048):
            result.update(word(direct.getrandbits(32)))
        rng = stream(seed, "feedback")
        for i in range(512):
            result.update(real(rng.random()))
            for n in (1, 2, 3, 4, 255, 256, 257, 1000000000):
                result.update(word(rng.randrange(n)))
            for n in (108, 161, 214, 267, 322):
                result.update(sample(*rng.sample(range(n), 24)))
    require(result.hexdigest() == actual, "sampler disagreement")
    print("Verified 756 identities, 111 ordered role lists including the PT01 pilot, 64,000 fuel keys,",
          "seven tape sizes, 15,360 menus and mixed draws.", actual)


def main():
    entries = {"math": "replication_math_check.js", "browser": "check_replication.js",
               "legacy": "replication_legacy.js",
               "sampler": "replication_sampler_check.js", "viability": "replication_math_check.js"}
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("target", choices=entries)
    args, options = parser.parse_known_args()
    if args.target == "viability":
        if options:
            parser.error("no additional options for viability")
        options = ["--viability"]
    timer = Budget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(timer.root):
        timer.begin()
        with timer.batch():
            program = command(entries[args.target])
            left = min(timer.end-monotonic()-1, 142)
            if left <= 1:
                raise Pause("insufficient time for Node check")
            env = environment(left-1)
            if args.target in ("browser", "legacy"):
                scratch = ROOT / ".work" / "replication-browser"
                if (not plain(scratch.parent) or not plain(scratch)
                        or not scratch.resolve().is_relative_to(ROOT)):
                    raise ValueError("unsafe browser test destination")
                scratch.mkdir(parents=True, exist_ok=True)
                for key in ("TEMP", "TMP", "TMPDIR"):
                    env[key] = str(scratch)
                modules = Path(program[0]).resolve().parents[1] / "node_modules"
                if modules.is_dir():
                    env.setdefault("NODE_PATH", str(modules))
            status = subprocess.run([*program, *options], env=env, cwd=ROOT, timeout=left,
                                    capture_output=True, encoding="utf8", errors="replace",
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if args.target not in ("sampler", "viability"):
                print(status.stdout, end="", flush=True)
            if status.stderr:
                print(status.stderr, end="", file=sys.stderr, flush=True)
            timer.check()
            status.check_returncode()
            if args.target == "sampler":
                verify_draws(status.stdout, timer)
            if args.target == "viability":
                from tools.replication_finite import frontier
                frontier(status.stdout, timer.check)
    print("Wall seconds", round(monotonic()-START, 3), "parent peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as problem:
        print(problem, file=sys.stderr)
        raise SystemExit(75)
