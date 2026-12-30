"""Offline entry point. All paths are relative to this checkout."""
import os
from time import monotonic

STARTED = monotonic()

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def local_file(name):
    target = (ROOT / name).resolve()
    if not target.is_relative_to(ROOT):
        raise ValueError("path must be within this project")
    return target


REPORT_STUDIES = ("original", "matched", "multi", "feedback", "practice", "choices",
                  "precision", "adapt", "support", "orders", "retention", "replication", "altitude")


def report_minutes(args):
    """Allow for each additional complete replay while enforcing a single wall budget."""
    includes_nh = (not args.original_only and (args.run, args.sensitivity) == ("009", "010")
                   and (ROOT / "runs/1150/index.bin").is_file())
    if includes_nh and (ROOT / "runs/1151/index.bin").is_file():
        return 480 if args.from_study == "altitude" else 840
    return 360 if includes_nh else 40


def report_sequence(args):
    """Select an explicit suffix. Existing HTML never counts as a completed rebuild."""
    stages = ["original"]
    if not args.original_only and (args.run, args.sensitivity) == ("009", "010"):
        def scored(number):
            return (ROOT / "runs" / number / "scores.json").is_file()

        if scored("041"):
            if scored("042"):
                stages.append("matched")
            stages.append("multi")
        if scored("081"):
            stages.append("feedback")
        if scored("121"):
            stages.extend(["practice", "choices"])
        if scored("123"):
            stages.append("precision")
        if scored("1042"):
            stages.append("adapt")
        if scored("1142") and scored("1143"):
            stages.append("support")
            study = ROOT / "runs" / "1148"
            if all((study / part / "index.json").is_file()
                   for part in ("audit", "replay", "analyze", "uniform", "extension", "history")):
                stages.append("orders")
                if (study / "fresh/index.json").is_file() and (ROOT / "runs/1149/index.json").is_file():
                    stages.append("retention")
        if (ROOT / "runs/1150/index.bin").is_file():
            stages.append("replication")
        elif (ROOT / "report/replication_index.json").is_file():
            raise ValueError("published replication has no complete 1150 index")
        high_index = (ROOT / "runs/1151/index.bin").is_file()
        closure = (ROOT / "configs/altitude-closure.json").is_file()
        if high_index and closure and "replication" in stages:
            stages.append("altitude")
        elif high_index or closure or any((ROOT / "report" / n).is_file() for n in
                                         ("altitude_index.json", "altitude.json", "altitude.html")):
            raise ValueError("altitude rebuild requires 1150 and 1151 indexes and the 1151 closure")
    if args.from_study not in stages:
        raise ValueError("study not available for this rebuild: " + args.from_study)
    return stages[stages.index(args.from_study):]


def run_retention(arguments):
    """Keep a paused study distinct from a completed verification or case export."""
    from autocurriculum.retention.cli import main as retention
    from autocurriculum.runtime import Pause
    try:
        return retention(arguments, STARTED)
    except (Pause, KeyboardInterrupt) as exc:
        if arguments[:1] == ["replay"] and "--verify" not in arguments:
            hint = "Continue with retention replay --resume."
        elif arguments[:1] == ["report"]:
            hint = "Restart the retention report stage."
        else:
            hint = "Repeat the same command."
        print("Incomplete retention study.", str(exc) or "Interrupted.", hint, file=sys.stderr)
        raise SystemExit(130 if isinstance(exc, KeyboardInterrupt) else 75) from None


def run_replication(arguments):
    from autocurriculum.replication.cli import main as replication
    from autocurriculum.runtime import Pause
    try:
        return replication(arguments, STARTED)
    except (Pause, KeyboardInterrupt) as exc:
        hint = ("Repeat with --resume." if arguments[:1] in (["train"], ["score"], ["clock-train"])
                else "Repeat the same command.")
        print("Incomplete NH pass.", str(exc) or "Interrupted.", hint, file=sys.stderr)
        raise SystemExit(130 if isinstance(exc, KeyboardInterrupt) else 75) from None


def run_altitude(arguments):
    from autocurriculum.altitude.cli import main as altitude
    from autocurriculum.runtime import Pause
    try:
        return altitude(arguments, STARTED)
    except (Pause, KeyboardInterrupt) as exc:
        hint = ("Repeat with --resume." if arguments[:1] in (["verify"], ["score"])
                else "Check preflight first." if arguments[:1] == ["bind"] else "Repeat the same command.")
        print("Incomplete high-start check.", str(exc) or "Interrupted.", hint, file=sys.stderr)
        raise SystemExit(130 if isinstance(exc, KeyboardInterrupt) else 75) from None


def rebuild_stage(stage, args):
    """All studies share the original command's start time and wall-clock allowance."""
    if stage == "original":
        from autocurriculum.report import build_report
        return build_report(args.run, args.sensitivity, minutes=args.minutes, start=STARTED)
    if stage == "matched":
        from autocurriculum.matched.workflow import run
        return run("report", minutes=args.minutes, start=STARTED)
    if stage == "multi":
        from autocurriculum.multi.report import build
        return build("041", minutes=args.minutes, start=STARTED)
    if stage == "choices":
        from autocurriculum.practice.first_report import build
        return build(args.minutes, STARTED)
    command = ["report", "--minutes", str(args.minutes)]
    if stage == "feedback":
        from autocurriculum.feedback.cli import main as feedback
        return feedback(command, STARTED, local_file)
    if stage == "practice":
        from autocurriculum.practice.cli import main as practice
        return practice(command, STARTED, local_file)
    if stage == "precision":
        from autocurriculum.precision.cli import main as precision
        return precision(command, STARTED)
    if stage == "support":
        from autocurriculum.support.cli import main as support
        return support(command, STARTED)
    if stage == "orders":
        from autocurriculum.orders.cli import main as orders
        return orders(command, STARTED)
    if stage == "retention":
        return run_retention(command)
    if stage == "replication":
        return run_replication(command)
    if stage == "altitude":
        return run_altitude(command)
    if stage == "adapt":
        from autocurriculum.adapt.cli import main as adapt
        return adapt(command, STARTED)
    raise ValueError("unknown report stage")


def rebuild_reports(args):
    from autocurriculum.runtime import Pause
    stages = report_sequence(args)
    for index, stage in enumerate(stages, 1):
        print(f"Rebuilding {index}/{len(stages)} {stage}", flush=True)
        try:
            rebuild_stage(stage, args)
        except (Pause, KeyboardInterrupt):
            if not args.original_only and (args.run, args.sensitivity) == ("009", "010"):
                print(f"Continue with python run.py report --from-study {stage} --minutes {args.minutes}")
                print("Allow enough time for this study. Earlier studies will be skipped.")
            else:
                print("Repeat this report command with enough time for one study.")
            raise
    print("Rebuilt studies:", ", ".join(stages))


def main():
    os.chdir(ROOT)
    machine = sys.argv[1:3] == ["retention", "case"] or sys.argv[1:2] in (["replication"], ["altitude"])
    if not (machine and "--json" in sys.argv[2:]):
        print(f"Python {sys.version.split()[0]} {sys.executable} | data=synthetic/offline | CPU threads=1", flush=True)
    if sys.argv[1:2] == ["multi"]:
        from autocurriculum.multi.cli import main as multi
        return multi(sys.argv[2:], STARTED, local_file)
    if sys.argv[1:2] == ["feedback"]:
        from autocurriculum.feedback.cli import main as feedback
        return feedback(sys.argv[2:], STARTED, local_file)
    if sys.argv[1:2] == ["practice"]:
        from autocurriculum.practice.cli import main as practice
        return practice(sys.argv[2:], STARTED, local_file)
    if sys.argv[1:2] == ["window"]:
        from autocurriculum.window.cli import main as window
        return window(sys.argv[2:], STARTED)
    if sys.argv[1:2] == ["support"]:
        from autocurriculum.support.cli import main as support
        return support(sys.argv[2:], STARTED)
    if sys.argv[1:2] == ["orders"]:
        from autocurriculum.orders.cli import main as orders
        return orders(sys.argv[2:], STARTED)
    if sys.argv[1:2] == ["retention"]:
        return run_retention(sys.argv[2:])
    if sys.argv[1:2] == ["replication"]:
        return run_replication(sys.argv[2:])
    if sys.argv[1:2] == ["altitude"]:
        return run_altitude(sys.argv[2:])
    if sys.argv[1:2] == ["adapt"]:
        from autocurriculum.adapt.cli import main as adapt
        return adapt(sys.argv[2:], STARTED)
    if sys.argv[1:2] == ["precision"]:
        from autocurriculum.precision.cli import main as precision
        return precision(sys.argv[2:],STARTED)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="cmd", required=True)
    subs.add_parser("demo", help="train and replay one tiny example")
    subs.add_parser("smoke", help="check arithmetic and task separation")
    subs.add_parser("multi", help="independent split replication, see multi --help")
    subs.add_parser("feedback", help="personalized practice and peer schedules, see feedback --help")
    subs.add_parser("practice", help="independent feedback study, see practice --help")
    subs.add_parser("precision", help="replication of 106 with 32 seeds per partition")
    subs.add_parser("support", help="test learned actions and feedback on new assignments")
    subs.add_parser("orders", help="replay frozen policies with six common action orders")
    subs.add_parser("retention", help="check all six orders on the same student and launch")
    subs.add_parser("replication", help="test the six-order effect on independent NH students")
    subs.add_parser("altitude", help="test frozen NH strategies from higher launch states")
    subs.add_parser("adapt", help="independent tests of feedback and fuel grouping")
    subs.add_parser("window", help="exchange only the later part of a curriculum")
    choices = subs.add_parser("choices", help="inspect the first different lesson for each R pair")
    choices.add_argument("--minutes", type=float, default=5)
    choices.add_argument("--check", action="store_true", help="compare with the saved report without writing")
    coach = subs.add_parser("coach", help="inspect a real 031 draw and verify both implementations")
    coach.add_argument("--run", choices=("031","040","041","042"), default="041")
    coach.add_argument("--job", default="S11-4861171-adaptive", help="031 training job in the selected run")
    coach.add_argument("--step", type=int, default=40000, help="training step to inspect, 0 for first draw")
    matched = subs.add_parser("matched", help="independent study of a fixed historical practice profile")
    matched.add_argument("phase", choices=("register","train","audit","lock","score","report"))
    matched.add_argument("--minutes",type=float,default=20)
    matched.add_argument("--resume", action="store_true")
    matched.add_argument("--max-batches",type=int)
    exp = subs.add_parser("experiment", help="advance a numbered run in bounded atomic batches")
    exp.add_argument("--minutes", type=float, default=20)
    exp.add_argument("--run", default="009")
    exp.add_argument("--resume", action="store_true")
    exp.add_argument("--config", help="JSON configuration, defaults to the saved run or study")
    exp.add_argument("--max-batches", type=int)
    dev = subs.add_parser("analyze", help="rebuild a development summary")
    dev.add_argument("--run", default="003")
    for name, help_text in (("summarize", "rebuild CSV tables from saved sealed score vectors"),
                            ("report", "rebuild tables and self-contained interactive HTML")):
        tab = subs.add_parser(name, help=help_text)
        tab.add_argument("--run", default="009")
        tab.add_argument("--sensitivity", default="010")
        tab.add_argument("--minutes", type=float, default=None if name == "report" else 10,
                         help=("total time in minutes. Default 360 with study 1150, 40 otherwise"
                               if name == "report" else "time in minutes, default 10"))
        if name == "report":
            tab.add_argument("--from-study", choices=REPORT_STUDIES, default="original",
                             help="start at this study and include all subsequent available studies")
            tab.add_argument("--original-only", action="store_true", help="rebuild study 007 alone")
    for task in ("audit", "lock", "score"):
        sub = subs.add_parser(task, help=task + " the registered offline evaluation")
        sub.add_argument("--run", default="009")
        sub.add_argument("--minutes", type=float, default=20)
        if task == "score":
            sub.add_argument("--max-batches", type=int)
    for action in ("export", "replay"):
        sub = subs.add_parser(action, help=action + " a teaching schedule")
        sub.add_argument("--run", default="009")
        sub.add_argument("--file", default="exports/schedule.json")
        if action == "export":
            sub.add_argument("--job", required=True)
    args = parser.parse_args()
    if args.cmd == "choices":
        from autocurriculum.practice.first_report import build as first_choices
        return first_choices(args.minutes, STARTED, check=args.check)
    if args.cmd == "coach":
        from autocurriculum.coach import explain
        return explain(args.run, args.job, args.step, STARTED)
    if args.cmd == "matched":
        from autocurriculum.matched.workflow import run
        return run(args.phase,args.minutes,start=STARTED,resume=args.resume,limit=args.max_batches)
    if args.cmd in {"demo", "smoke"}:
        from autocurriculum import example
        return getattr(example, args.cmd)()
    from autocurriculum import batches
    from autocurriculum.codec import read_json
    from autocurriculum.runtime import Budget
    folder = batches.run_path(args.run)
    if args.cmd == "report":
        if args.minutes is None:
            args.minutes = report_minutes(args)
        return rebuild_reports(args)
    if args.cmd == "summarize":
        from autocurriculum.tables import make_tables
        return make_tables(args.run, args.sensitivity, minutes=args.minutes, start=STARTED)
    if args.cmd == "analyze":
        from autocurriculum.development import display
        return display(folder)
    if args.cmd == "audit":
        from autocurriculum.audit import audit
        return audit(args.run, args.minutes, start=STARTED)
    if args.cmd == "lock":
        from autocurriculum.sealed import lock_run
        print("locked", lock_run(args.run, args.minutes, start=STARTED))
        return
    if args.cmd == "score":
        from autocurriculum.sealed import score_run
        new = score_run(args.run, args.minutes, start=STARTED, max_batches=args.max_batches)
        print(new, "new sealed evaluations")
        return
    if args.cmd == "experiment":
        cfg = folder/"config.json"
        if args.config:
            cfg = local_file(args.config)
        elif not cfg.is_file():
            cfg = ROOT/"configs"/("sensitivity.json" if args.run == "010" else "study.json")
        return batches.experiment(args.run, read_json(cfg), resume=args.resume, minutes=args.minutes,
                                  max_batches=args.max_batches, start=STARTED)
    if args.cmd == "export":
        dest = local_file(args.file)
        if dest.exists():
            raise ValueError("choose a new schedule file")
        print(batches.export_schedule(folder, args.job, dest), "episodes saved")
    if args.cmd == "replay":
        print("replay ok", batches.replay_schedule(folder, local_file(args.file), Budget(3)))


if __name__ == "__main__":
    from autocurriculum.runtime import Pause
    try:
        main()
    except (KeyboardInterrupt, Pause) as exc:
        needs_flag = sys.argv[1:2]==["experiment"] or sys.argv[1:3] in (
            ["multi","train"], ["matched","train"], ["feedback","train"], ["practice","train"],
            ["precision","train"], ["adapt","train"], ["adapt","develop"], ["window","train"],
            ["support","develop"], ["support","train"])
        hint = "Re-run with --resume." if needs_flag else "Repeat this command to continue."
        print("Paused.", str(exc) or "Interrupted.",
              "" if sys.argv[1:2] == ["report"] else hint)
        sys.exit(130 if isinstance(exc, KeyboardInterrupt) else 0)
    except (ValueError, OSError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(2)
