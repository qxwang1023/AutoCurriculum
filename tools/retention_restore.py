"""Replay 031 or 032 from a clean, authenticated source extraction.

Use tools/package.py VERSION --restore --check-report once. The archived
implementation reads the indexed inputs in the original checkout, verifies
each requested stage, and renders from the extracted web assets in memory.
The older 031 extraction is checked against its own manifest.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import os
import sys
from time import monotonic
from zipfile import ZipFile

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.codec import hash_file, read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.retention.protocol import Budget
from autocurriculum.runtime import exclusive, working_set_peak

STAGES = {
    "031": ("source", "audit", "replay", "analyze", "uniform", "extension", "history", "fresh",
            "findings", "report"),
    "032": ("source", "preflight", "replay", "summary", "view", "report"),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def extraction(root, timer, version):
    with timer.batch():
        path = root / "versions" / version
        tree = root / ".work" / ("restore-"+version)
        require(tree.is_dir() and tree.resolve() == tree and not tree.is_symlink(),
                "prepare .work/restore-"+version+" with tools/package.py --restore")
        manifest = read_json(path/"manifest.json")
        require(manifest["version"] == version and hash_file(path/"source.zip") == manifest["sha256"],
                "source archive mismatch")
        members = manifest["sources"]
        pending = [tree]
        files = {}
    while pending:
        with timer.batch():
            for item in pending.pop().iterdir():
                timer.check()
                require(not item.is_symlink() and not getattr(item, "is_junction", lambda:False)()
                        and item.resolve() == item, "linked source")
                if item.is_dir():
                    pending.append(item)
                else:
                    files[item.relative_to(tree).as_posix()] = item
    require(set(files) == set(members), "incomplete or extra source members")
    with ZipFile(path/"source.zip") as archive:
        require(sorted(archive.namelist()) == sorted(members), "source member list")
        for offset in range(0, len(members), 64):
            with timer.batch():
                for key in list(members)[offset:offset+64]:
                    timer.check()
                    require(sha256(archive.read(key)).hexdigest() == members[key] == hash_file(files[key]),
                            "extracted source mismatch " + key)
                    if version == "032":
                        require(hash_file(root/key) == members[key], "032 checkout mismatch " + key)
    print("Authenticated", version, len(files), "source files", flush=True)
    return tree


def load_study(root, tree, version):
    # Retain the original guard and lock. All later project imports must resolve
    # to the extracted package, including modules loaded lazily while rendering.
    for name in tuple(sys.modules):
        if name == "autocurriculum" or name.startswith("autocurriculum."):
            del sys.modules[name]
    sys.path[0] = str(tree)
    if version == "031":
        from autocurriculum.orders import cli, report
        execute = cli.run
    else:
        from autocurriculum.retention import cli, report
        execute = cli.execute
    original = report.render

    def archived_assets(requested, *values):
        require(requested == root, "unexpected data root")
        return original(tree, *values)

    report.render = archived_assets
    return execute


def view(timer):
    """Recompute the summary and re-render the verified catalogue, JSON and CSVs."""
    from autocurriculum.retention.protocol import Archive
    from autocurriculum.retention.storage import Store
    from autocurriculum.retention.statistics import summary
    from autocurriculum.retention.report import MEMBERS, LIMIT, verify_view

    with timer.batch():
        inventory = read_json(ROOT / "versions/032/manifest.json")
        archive = Archive(timer)
        store = Store(archive)
        require(store.closed, "unsealed study")
        records = {name: sha for name, sha in inventory["records"].items()
                   if name.startswith("runs/1149/")}
        require(len(records) == 56, "incorrect 1149 file set")
        for key, digest in records.items():
            timer.check()
            path = ROOT / key
            require(path.resolve() == path and path.parent == ROOT / "runs/1149"
                    and hash_file(path) == digest, "changed 1149 record")
    results = summary(archive, store)
    with timer.batch():
        outputs = {}
        for name in sorted(MEMBERS):
            timer.check()
            path = ROOT / "report" / name
            require(path.resolve() == path and path.stat().st_size <= LIMIT, "invalid report path")
            raw = path.read_bytes()
            require(sha256(raw).hexdigest() == inventory["outputs"]["report/"+name],
                    "changed report " + name)
            outputs[name] = raw
        verify_view(ROOT, outputs, results, timer.check)
    print("Verified 1149 receipts, summary, extracted renderer and", len(outputs),
          "shipped products. Uses the existing catalogue and tables. No flight replay.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=STAGES)
    parser.add_argument("stage")
    parser.add_argument("--minutes", type=float)
    args = parser.parse_args()
    if args.stage not in STAGES[args.version]:
        parser.error("choose from " + ", ".join(STAGES[args.version]))
    if args.minutes is None:
        args.minutes = 160 if (args.version, args.stage) == ("032", "report") else 90
    args.verify, args.resume, args.max_batches, args.max_splits = True, False, None, None
    budget = ReplayBudget if args.version == "031" else Budget
    timer = budget(args.minutes, root=ROOT, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        tree = extraction(ROOT, timer, args.version)
        with timer.batch():
            execute = load_study(ROOT, tree, args.version)
        if args.stage == "view":
            view(timer)
        elif args.stage != "source":
            execute(args, timer)
        with timer.batch():
            modules = [mod for name, mod in sys.modules.items()
                       if name == "autocurriculum" or name.startswith("autocurriculum.")]
            for mod in modules:
                require(Path(mod.__file__).resolve().is_relative_to(tree), "mixed implementation roots")
        print("Verified extracted", args.version, args.stage, len(modules), "modules", timer.batches,
              "batches", "elapsed", round(monotonic()-START, 3), "max", round(timer.max_elapsed, 3),
              "peak", working_set_peak())


if __name__ == "__main__":
    main()
