"""Run local Chromium tests against the portable page, optionally with Python as a flight oracle."""

from argparse import ArgumentParser
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.case_cli import examples
from autocurriculum.altitude.cases import one_case
from autocurriculum.altitude.estimation import primary
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.publication import read
from autocurriculum.altitude.workflow import open_store
from autocurriculum.codec import canonical
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.protocol import plain
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools.replication_node import command, environment

MODES = ("basic","angles","controls","tables","language","responsive","downloads","errors","portable",
         "noscript","oracle")


def oracle(store, cohort):
    """One known outcome in each available direction plus two non-endpoint trials."""
    report = read(store, primary(store))
    selected = examples(report["panels"][cohort])
    requests = []
    for k, item in selected.items():
        if item is None:
            continue
        requests.append((item["split"], item["student"], tuple(item["start"]), item["paths"][0]["order"],
                         40000, True, item))
    requests.extend([(cohort+"36", 20, (24,-4,10), "201", 14000, True, None),
                     (cohort+"01", 1, (21,1,0), "012", 0, True, None)])
    values = []
    for args in requests:
        values.append(one_case(store, report, *args))
        print("Reference flight", len(values), "of", len(requests), "| Python steps", len(values)*160000, flush=True)
    with store.timer.batch():
        store.program.unchanged()
        store.unchanged()
    return values


def browser(timer, args, reference):
    dest = ROOT / ".work" / "altitude-browser"
    require(plain(dest.parent) and plain(dest) and dest.resolve().is_relative_to(ROOT),
            "unsafe browser scratch location")
    dest.mkdir(exist_ok=True, parents=True)
    target = dest / "preview" if args.preview else dest / "release" if args.candidate else ROOT / "report"
    require(plain(target) and target.is_dir() and target.resolve().is_relative_to(ROOT)
            and plain(target / "altitude.html"), "unknown or linked report location")
    options = ["--mode", args.mode]
    if args.edge:
        options.append("--edge")
    if args.preview:
        options.append("--preview")
    if args.candidate:
        options.append("--candidate")
    if args.screens:
        options.append("--screens")
    with timer.batch():
        node = command("check_altitude.js")
        seconds = min(timer.end-monotonic()-3, 138)
        if seconds <= 3:
            raise Pause("insufficient browser time")
        env = environment(seconds-2)
        for key in ("TEMP","TMP","TMPDIR"):
            env[key] = str(dest)
        location = Path(node[0]).resolve().parents[1] / "node_modules"
        if location.is_dir():
            env.setdefault("NODE_PATH", str(location))
        try:
            proc = subprocess.run([*node,*options], input=canonical(reference), capture_output=True,
                                  cwd=ROOT, timeout=seconds, env=env,
                                  creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except subprocess.TimeoutExpired as exc:
            raise Pause("browser time budget reached") from exc
        print(proc.stdout.decode("utf8","replace"), end="", flush=True)
        if proc.stderr:
            print(proc.stderr.decode("utf8","replace")[-2500:], file=sys.stderr, flush=True)
        timer.check()
        proc.check_returncode()


def main():
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--mode", default="basic", help="comma-separated checks from "+", ".join(MODES))
    parser.add_argument("--edge", action="store_true", help="use Edge instead of Chrome on Windows")
    parser.add_argument("--screens", action="store_true", help="capture selected views under the scratch folder")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--preview", action="store_true", help="read a local engineering fixture, no released data")
    source.add_argument("--candidate", action="store_true", help="check staged assets with the signed report data")
    parser.add_argument("--panel", choices=("NH","SH"), help="required for the independent flight oracle only")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    modes = args.mode.split(",")
    if any(mode not in MODES for mode in modes) or len(set(modes)) != len(modes):
        parser.error("unknown or repeated check")
    if ("oracle" in modes) != bool(args.panel) or (args.preview and args.panel):
        parser.error("choose --panel NH or SH with oracle on the released page only")
    timer = Budget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        if args.panel:
            reference = oracle(open_store(timer),args.panel)
        else:
            timer.begin()
            reference = []
        browser(timer,args,reference)
    print("Wall s",round(monotonic()-START,3),"| batches",timer.batches,
          "| max batch s",round(timer.max_elapsed,3),"| parent peak B",working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as problem:
        print(problem, file=sys.stderr)
        raise SystemExit(75)
