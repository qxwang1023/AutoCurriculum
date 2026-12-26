"""Reproduce a whole stored batch with no evaluation files available to training."""
import argparse
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.runtime import exclusive
from autocurriculum.support.design import prepare
from autocurriculum.support.workflow import train


def restricted(ctx, key):
    if not ctx.sealed or key not in ctx.meta["jobs"]:
        raise ValueError("choose a registered SH or SC training batch")
    name = key.split("-")[0]
    split = ctx.data["splits"][name]
    only = {k: {"train": split[k]["train"]} for k in ("files", "archives")}
    return replace(ctx, data={"splits": {name: only}})


def guard(root, active, allowed):
    """Check file reads only in this process, and only during the reference replay."""
    def access(event, args):
        if not active or event != "open" or not isinstance(args[0], (str, bytes)):
            return
        if isinstance(args[0], bytes):
            raise ValueError("unrecognized file during isolated training")
        path = Path(args[0]).resolve()
        if path.is_relative_to(root/"runs") and path not in allowed:
            raise ValueError("unexpected run file during isolated practice")
    return access


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", choices=("1142", "1143"))
    parser.add_argument("--batch", help="one enrolled dyad, default the first")
    parser.add_argument("--minutes", type=float, default=4)
    args = parser.parse_args(argv)
    timer = SeriesBudget(args.minutes, ROOT, allow_acceptance=True)
    with exclusive(ROOT):
        ctx = prepare(timer, args.run)
        key = args.batch or ctx.meta["jobs"][0]
        clean = restricted(ctx, key)
        paths = {ROOT/"runs/1100"/key.split("-")[0]/"train.json.gz",
                 ctx.folder/"batches"/(key+".json.gz"), ctx.folder/"receipts"/(key+".json")}
        active = []
        sys.addaudithook(guard(ROOT, active, paths))
        active.append(True)
        try:
            if not train(timer, clean, replay=key):
                raise ValueError("unavailable reference")
        finally:
            active.clear()
        print(args.run, "all decisions, trajectories, estimates and masks reproduced with only training inputs")


if __name__ == "__main__":
    main(sys.argv[1:])
