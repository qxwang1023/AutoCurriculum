"""Verify a resumed SC01 audit against an uninterrupted in-memory recomputation."""
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for env in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[env] = "1"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import canonical, fingerprint, hash_file, read_json
from autocurriculum.orders.baseline import audit_split
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import audited, panels
from autocurriculum.orders.evidence import unpacked
from autocurriculum.runtime import exclusive


def compare(timer, subjects, series, record=None):
    path = series.paths["SC01"]
    original = hash_file(path)
    timestamp = path.stat().st_mtime_ns
    before = timer.folder / "interrupt.json"
    evidence = read_json(before)
    if evidence["binding"] != series.identity or evidence["file"] != original:
        raise ValueError("first audit unit changed")
    saved, receipt = unpacked(path, series.identity, "SC01")
    computed = audit_split(subjects["SC"], "SC01")
    if (canonical(saved) != canonical(computed) or fingerprint(computed) != receipt["sha"]
            or hash_file(path) != original or path.stat().st_mtime_ns != timestamp):
        raise ValueError("resumed unit differs from continuous recomputation")
    proof = dict(interrupt=hash_file(before), file=original, science=receipt["sha"],
                 split="SC01", unchanged_before_index=True, bytes=path.stat().st_size)
    if record:
        if timestamp != evidence["mtime_ns"] or series.closed:
            raise ValueError("original recovery evidence cannot be established")
        timer.write_once("recovery.json", canonical(proof) + b"\n")
    elif read_json(timer.folder / "recovery.json") != proof:
        raise ValueError("changed recovery record")
    print("SC01 uninterrupted result identical", proof, flush=True)


def main(args):
    if args not in ([], ["--interrupt-first-write"], ["--record-resumption"]):
        raise ValueError("run without arguments to verify the saved evidence")
    timer = ReplayBudget(3, start=START, allow_acceptance=not args)
    with exclusive(ROOT):
        timer.begin()
        subjects = panels(timer)
        fault = args == ["--interrupt-first-write"]
        with timer.batch():
            series = audited(timer, subjects, create=fault)
            if fault:
                if series.closed or any(p.exists() for p in series.paths.values()):
                    raise ValueError("refuse to interrupt an existing run")
                path = series.paths["SC01"]

                def interrupt(key):
                    timer.check()
                    proof = dict(file=hash_file(path), binding=series.identity, split=key,
                                 mtime_ns=path.stat().st_mtime_ns, signal=73,
                                 phase="after atomic unit, before journal and index")
                    timer.write_once("interrupt.json", canonical(proof) + b"\n")
                    timer.check()
                    print("Interrupting after first atomic write", proof, flush=True)
                    os._exit(73)

                series.compute("SC01", lambda: audit_split(subjects["SC"], "SC01"),
                               after_write=interrupt)
                raise RuntimeError("fault injection did not execute")
            if args:
                if not series.paths["SC01"].is_file() or not (timer.folder / "interrupt.json").is_file():
                    raise ValueError("no indication of interruption")
                if series.compute("SC01", lambda: None):
                    raise ValueError("first unit unexpectedly missing")
            compare(timer, subjects, series, record=bool(args))


if __name__ == "__main__":
    main(sys.argv[1:])
