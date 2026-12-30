"""Recreate the 1151 input ledger from the previous archive and frozen launch audit."""

import argparse
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import canonical, fingerprint, hash_file, read_json
from autocurriculum.replication.enrollment import NAMES, ROSTER, require
from autocurriculum.replication.evidence import INDEX, PRIMARY, TRAIN, VERIFY, Store
from autocurriculum.replication.protocol import BASE_INPUTS, DOCUMENTS, Budget, Study, checked
from autocurriculum.runtime import exclusive, working_set_peak

FILE = "configs/altitude-inputs.json"
BASE = "0c628e204977846016fecd3bad792407b24f69ef"
GRID = "ea0a9450804d169e59638b4ef826f93274ff3c7b"
MANIFEST = "2dae0029f441de074f0b3d89749444b152e1628067331cb939ce338cc8f1496b"
AUDITS = ("configs/altitude-grid.json", "configs/altitude-history.json",
          "autocurriculum/altitude/__init__.py", "autocurriculum/altitude/grid.py",
          "autocurriculum/altitude/reverse.py", "tools/altitude_origins.py",
          "tools/altitude_catalog.py", "tools/altitude_prior.py", "tools/altitude_reachability.py",
          "tools/altitude_pilot.py", "docs/altitude-origins.md", "docs/altitude-origins.zh-CN.md")


def ledger(root, timer):
    """Audit program, roster, primary bytes and old gates without any practice."""
    with timer.batch():
        archive = read_json(checked(root / "versions/033/manifest.json", MANIFEST))
        require(archive["version"] == "033", "wrong source inventory")
        study = Study.open(timer)
        old = Store(study, primary_only=True)
        require(tuple(old.data) == PRIMARY and old.gate().passes(study.plan["match"]),
                "incomplete 033 primary record or practice mismatch")
        for name in NAMES:
            old.outcome(name)
            require(old.training(name)[1].passes(study.plan["match"]), "unmatched split " + name)
        prior = study.plan["base"]
        references = {
            "versions/033/manifest.json": MANIFEST, "versions/033/source.zip": archive["sha256"],
            "versions/032/manifest.json": prior["manifest"], "versions/032/source.zip": prior["source_zip"],
            **DOCUMENTS,
        }
        for key in BASE_INPUTS:
            section = "records" if key.startswith("runs/") else "sources"
            references[key] = archive[section][key]
        references["configs/practice/089.json"] = archive["sources"]["configs/practice/089.json"]
        programs = {k: h for k, h in archive["sources"].items()
                    if k.startswith("autocurriculum/") and k.endswith(".py")}
        raw = {"runs/1150/" + f: archive["records"]["runs/1150/" + f] for f in PRIMARY}
        baseline = {k: archive["outputs"][k] for k in ("report/replication.json", "report/retention.json")}
        older = {k: v for k, v in archive["records"].items() if k.startswith(
            ("runs/1100/", "runs/1142/", "runs/1143/", "runs/1148/", "runs/1149/"))}
        for j, (path, digest) in enumerate({**references, **programs, **raw, **baseline}.items()):
            if not j % 12:
                timer.check()
            checked(root / path, digest)
        panel = read_json(root / ROSTER)
        require(panel["identity"] == fingerprint(study.panel), "changed split order")
        seeds = [v["seed"] for v in study.panel.values()]
        ids = [i for spec in study.panel.values() for i in spec["seeds"]]
        require(len(seeds) == 36 and len(ids) == 720 and len(set(seeds + ids)) == 756,
                "incomplete or repeated enrollment")
        new = {path: hash_file(root / path) for path in AUDITS}
        return dict(schema=1, study="1151", base_commit=BASE, launch_audit_commit=GRID,
                    base_program=study.identity.hex(), base_tags={k: old.tags[k].hex() for k in (TRAIN, VERIFY, INDEX)},
                    references=references, raw=raw, programs=programs, launch_audit=new, prior_reports=baseline,
                    historical_validation=dict(catalog="versions/033/manifest.json", count=len(older),
                                                digest=fingerprint(older), runs=["1100", "1142", "1143", "1148", "1149"]),
                    roster=dict(path=ROSTER, field="splits", digest=panel["identity"], order=list(NAMES),
                                split_seeds=seeds, students=720, ordered_student_seeds_sha256=fingerprint(ids),
                                pairs="adjacent within each ordered block of 20"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        data = ledger(ROOT, timer)
        with timer.batch():
            if args.json:
                print(canonical(data).decode("utf8"))
                return
            require(canonical(data) == canonical(read_json(ROOT / FILE)), "changed 1151 input ledger")
    print("Verified", len(data["raw"]), "old primary files,", len(data["programs"]),
          "archived modules,", len(data["roster"]["order"]), "NH splits.")
    print("Ledger", fingerprint(data), "wall", round(monotonic() - start, 3), "s, max batch",
          round(timer.max_elapsed, 3), "s, peak", working_set_peak(), "B")


if __name__ == "__main__":
    main()
