"""Replay 033 with an authenticated extraction and the repository's indexed records.

First run python -S -B tools/package.py 033 --check-report --restore once.
Then run python -I -S -B tools/replication_restore.py view, or choose a full
reconstruction. No imported project module may come from the working tree.
"""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path, PurePosixPath
import sys
from time import monotonic
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "033"
EXPECTED_STAGES = ("source", "summary", "view", "replay", "clock", "report")


def ensure(value, message):
    if not value:
        raise ValueError(message)


def digest(item):
    with item.open("rb") as stream:
        result = sha256()
        for block in iter(lambda: stream.read(1024*1024), b""):
            result.update(block)
    return result.hexdigest()


def ordinary(path):
    return (not path.is_symlink() and not getattr(path, "is_junction", lambda: False)()
            and path.resolve() == path)


def scan(root, tree, summary, guard):
    """Compare the complete extracted file set before importing any of it."""
    bundle = root / "versions" / ARCHIVE / "source.zip"
    ensure(ordinary(bundle) and digest(bundle) == summary["sha256"], "source archive digest")
    members = summary["sources"]
    ensure(summary["version"] == ARCHIVE and isinstance(members, dict) and members,
           "missing source inventory")
    ensure(ordinary(tree) and tree.is_dir(), "prepare a clean .work/restore-033 extraction first")
    pending = [tree]
    actual = set()
    while pending:
        for path in pending.pop().iterdir():
            guard()
            ensure(ordinary(path), "linked source")
            if path.is_dir():
                pending.append(path)
            else:
                ensure(path.is_file(), "unexpected source entry")
                actual.add(path.relative_to(tree).as_posix())
    ensure(actual == members.keys(), "missing or extra extracted file")
    with ZipFile(bundle) as archive:
        ensure(sorted(archive.namelist()) == sorted(actual), "archive source list or duplicate")
        for key, expected in members.items():
            guard()
            rel = PurePosixPath(key)
            ensure(rel.as_posix() == key and not rel.is_absolute() and ".." not in rel.parts
                   and ":" not in key and "\\" not in key, "invalid archive path")
            info = archive.getinfo(key)
            local = tree / key
            ensure(info.file_size == local.stat().st_size and info.file_size < 32_000_000,
                   "unexpected member size " + key)
            ensure(digest(local) == expected == sha256(archive.read(key)).hexdigest(),
                   "changed archive member " + key)
    return len(actual)


def imported(tree):
    modules = [m for name, m in tuple(sys.modules.items()) if name == "autocurriculum"
               or name.startswith("autocurriculum.") or name == "tools" or name.startswith("tools.")]
    for mod in modules:
        path = getattr(mod, "__file__", None)
        ensure(path and Path(path).resolve().is_relative_to(tree), "mixed code roots")
    return len(modules)


def manifest_inputs(root, store, doc):
    """Require exact 1150 bytes and sourced documents, including independent trajectory records."""
    from autocurriculum.replication.analysis import REVIEWERS, SETTINGS
    from autocurriculum.replication.evidence import INDEX, RESULT
    from autocurriculum.replication.protocol import DOCUMENTS

    timer = store.timer
    with timer.batch():
        names = {key for key in doc["records"] if key.startswith("runs/1150/")}
        ensure(names == {"runs/1150/"+x for x in store.tags} and INDEX in store.data,
               "incomplete study inventory")
        for name in names:
            timer.check()
            target = root / name
            ensure(ordinary(target) and digest(target) == doc["records"][name], "changed record " + name)
        inputs = set(DOCUMENTS) | set(SETTINGS) | {"tools/"+n for n in REVIEWERS}
        inputs.update(k for k in doc["sources"] if k.startswith("docs/replication-paths-"))
        for name in inputs:
            timer.check()
            path = root / name
            ensure(ordinary(path) and digest(path) == doc["sources"][name], "changed input " + name)
        ensure(("runs/1150/clock-index.bin" in names) == (RESULT in store.data), "control inventory")
    print("Verified", len(names), "records in study 1150 and", len(inputs), "associated sources.")


def presentation(tree, store, summary, progress, rebuild, reference):
    """Take the renderer and every embedded asset from the clean tree."""
    from autocurriculum.replication import report
    from autocurriculum.replication.statistics import primary

    timer = store.timer
    folder = timer.root / "report"
    with timer.batch():
        report.safe_folder(timer.root, folder)
        expected = {k.removeprefix("report/"): h for k, h in summary["outputs"].items()
                    if k.startswith("report/replication")}
        ensure(expected.keys() == report.MEMBERS, "missing 033 output checksums")
        for k, h in expected.items():
            timer.check()
            ensure(digest(folder/k) == h, "changed output " + k)
    if rebuild:
        publication = report.compile_study(store, progress, reference=reference)
        files = report.data(publication, timer)
    else:
        with timer.batch():
            files = {k: (folder/k).read_bytes() for k in report.FILES}
    estimate = primary(store)
    with timer.batch():
        report.check_data(store, files, estimate)
        produced = report.delivery(tree, files, timer.check)
    report.publish(timer, folder, produced, verify=True)
    print("Reconstructed from practice." if rebuild else
          "Re-rendered from checked tables and recomputed endpoint. No practice or flight replay.")


def perform(tree, doc, timer, options):
    from autocurriculum.replication.cli import Progress, show
    from autocurriculum.replication.evidence import Store
    from autocurriculum.replication.enrollment import NAMES
    from autocurriculum.replication.protocol import Study
    from autocurriculum.replication.statistics import primary
    from autocurriculum.replication.workflow import check_program, replay

    stage = options.stage
    with timer.batch():
        study = Study.open(timer)
        store = Store(study)
        progress = Progress(timer, "extracted")
    manifest_inputs(timer.root, store, doc)
    if stage == "summary":
        show(primary(store))
    elif stage in ("view", "report"):
        presentation(tree, store, doc, progress, stage == "report", options.reference)
    elif stage in ("replay", "clock"):
        names = (options.split,) if options.split else NAMES
        count = replay(store, progress, names=names, reference=options.reference, clock=stage == "clock")
        print("Replayed", count, "splits from extracted numerical sources.")
    with timer.batch():
        check_program(store)
        progress.finish()


def main():
    start = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=EXPECTED_STAGES)
    parser.add_argument("--split", choices=[f"NH{i:02}" for i in range(1, 37)])
    parser.add_argument("--reference", action="store_true")
    parser.add_argument("--minutes", type=float, default=240)
    args = parser.parse_args()
    if args.split and args.stage != "replay":
        parser.error("--split is for primary replay only")
    if args.reference and args.stage not in ("replay", "clock", "report"):
        parser.error("this stage does not run a trainer")
    if not isfinite(args.minutes) or args.minutes <= 0:
        parser.error("choose a positive finite duration")
    sys.dont_write_bytecode = True
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    marker = ROOT / "STOP_REQUESTED"
    local = ROOT / "STATE.json"
    state = json.loads(local.read_bytes()) if local.is_file() else {}
    end = start + min(145., args.minutes*60)
    if state.get("status") in ("active", "acceptance"):
        end = min(end, start + (datetime.fromisoformat(state["deadline"])-datetime.now().astimezone()).total_seconds())

    def boundary():
        if marker.exists() or monotonic() >= end:
            raise SystemExit("Stopped before importing sources. Check stop marker and time allowance.")

    boundary()
    tree = ROOT / ".work" / "restore-033"
    manifest = ROOT / "versions/033/manifest.json"
    ensure(ordinary(manifest), "linked inventory")
    data = json.loads(manifest.read_bytes())
    n = scan(ROOT, tree, data, boundary)
    boundary()
    print("Checked", n, "extracted sources in", round(monotonic()-start, 3), "s.", flush=True)
    ensure(imported(tree) == 0, "project was already imported")
    sys.path[:] = [str(tree)] + [p for p in sys.path if p and not Path(p).resolve().is_relative_to(ROOT)]
    from autocurriculum.runtime import Pause, exclusive, working_set_peak
    from autocurriculum.replication.protocol import Budget

    try:
        timer = Budget(args.minutes, root=ROOT, start=start, allow_acceptance=True)
        with exclusive(ROOT):
            timer.begin()
            if args.stage != "source":
                perform(tree, data, timer, args)
            with timer.batch():
                count = imported(tree)
                ensure(count > 0, "no extracted implementation")
                ensure(data == json.loads(manifest.read_bytes()), "changed manifest during verification")
        print("Verified 033", args.stage, count, "extracted modules, elapsed", round(monotonic()-start, 3),
              "s. Longest numerical batch", round(timer.max_elapsed, 3), "s. Peak", working_set_peak())
    except Pause as reason:
        print(reason, file=sys.stderr)
        raise SystemExit(75) from None


if __name__ == "__main__":
    main()
