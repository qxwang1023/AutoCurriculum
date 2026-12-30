"""Replay one paired launch or a verified example. Step counts refer to paid practice."""

import argparse
from time import monotonic

from ..codec import canonical
from ..precision.policies import STEPS
from ..replication.enrollment import require
from ..runtime import exclusive, working_set_peak
from .cases import one_case
from .estimation import primary
from .examples import KINDS
from .panels import ROSTERS
from .protocol import Budget
from .publication import read
from .scoring import ORDERS
from .workflow import open_store


def parse(argv):
    parser = argparse.ArgumentParser(prog="run.py altitude case", description=__doc__, allow_abbrev=False)
    parser.add_argument("--panel", choices=ROSTERS, help="default NH for named examples")
    parser.add_argument("--example", choices=KINDS, help="first registered example in the requested direction")
    parser.add_argument("--list", action="store_true", help="list verified examples without reconstructing a student")
    parser.add_argument("--split", choices=(*ROSTERS["NH"], *ROSTERS["SH"]), metavar="NH01..36|SH01..36")
    parser.add_argument("--student", type=int, choices=range(1, 21), metavar="1..20")
    parser.add_argument("--start", type=int, nargs=3, metavar=("HEIGHT", "SPEED", "FUEL"))
    parser.add_argument("--step", type=int, choices=STEPS, default=40000, metavar="0,2000,...,40000")
    parser.add_argument("--order", choices=ORDERS, help="default indicated example order or 012 for manual starts")
    parser.add_argument("--replacements", action="store_true", help="also try every different thrust at the first loss")
    parser.add_argument("--minutes", type=float, default=5)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    manual = [args.split, args.student, args.start]
    if args.list:
        if any(manual) or args.example or args.order or args.replacements or args.step != 40000:
            parser.error("use --list with an optional --panel")
    elif args.example:
        if any(manual):
            parser.error("choose a named example or enter a student and launch")
    else:
        if not all(manual):
            parser.error("use --example or supply --split, --student and --start H V F")
        if args.panel and args.panel != args.split[:2]:
            parser.error("the named split belongs to a different panel")
        h, v, f = args.start
        if not (1 <= h <= 24 and -4 <= v <= 1 and 0 <= f <= 24):
            parser.error("height 1..24, speed -4..1 and fuel 0..24 are required")
    args.panel = args.panel or (args.split[:2] if args.split else "NH")
    return args


def examples(panel):
    result = {}
    for k in KINDS:
        band = panel["examples"][k]["band"]
        result[k] = panel["bands"][band]["cases"][k] if band else None
    return result


def resolve(args, report):
    reference = None
    if args.example:
        reference = examples(report["panels"][args.panel])[args.example]
        require(reference is not None, "no observed example of this type in any band")
        name = reference["split"]
        student = reference["student"]
        launch = tuple(reference["start"])
        order = args.order or reference["paths"][0]["order"]
    else:
        name, student = args.split, args.student
        launch, order = tuple(args.start), args.order or "012"
    return name, student, launch, order, args.step, args.replacements, reference


def print_case(data):
    print(data["split"], "student", data["student"], "| step", data["step"], "| launch",
          tuple(data["start"]), "| band", data["band"], "| priority", data["order"])
    print("Feasible", data["possible"], "| minimum fuel", data["need"], "| earliest possible loss",
          data["first_physical"], "| first different thrust", data["first_difference"])
    for label in ("live", "peer"):
        arm = data[label]
        print(label, "| mask", arm["mark"], "| all six", arm["all_six"], "| outcome", arm["outcome"],
              "| first loss", arm["first_loss"])
        print("     tick    height    speed    fuel    paid state     row   thrust    next state")
        for row in arm["steps"]:
            h, v, f = row["before"]
            marker = "*" if row["lost"] else " "
            print(f"{marker}    {row['tick']:>4}    {h:>6}    {v:>5}    {f:>4}    {row['exposure']:>10}  "
                  f"{row['row']:>6}   {row['action']:>6}    {row['after']}")
        if arm["pressure"]:
            print("Loss constraint", arm["pressure"]["barrier"], "| slack before loss", arm["pressure"]["remaining"])
        for trial in arm.get("replacements", ()):
            print("Hypothetical thrust", trial["thrust"], "| offered", trial["offered"],
                  "| actions", trial["actions"], "| outcome", trial["outcome"], "| first loss", trial["first_loss"])
    print("Practice seal", data["binding"], "| replay steps", data["replay_steps"], "| new paid steps 0")


def main(argv, start):
    args = parse(argv)
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(timer.root):
        store = open_store(timer)
        report = read(store, primary(store))
        if args.list:
            value = examples(report["panels"][args.panel])
        else:
            value = one_case(store, report, *resolve(args, report))
        with timer.batch():
            store.program.unchanged()
            store.unchanged()
    if args.json:
        print(canonical(value).decode("utf8"))
    else:
        if args.list:
            for k, item in value.items():
                if item:
                    print(k, item["band"], item["split"], item["student"], item["start"],
                          item["paths"][0]["order"])
                else:
                    print(k, "absent in all three bands")
        else:
            print_case(value)
        print("Elapsed s", round(monotonic()-start, 3), "| max batch s",
              round(timer.max_elapsed, 3), "| peak B", working_set_peak())
