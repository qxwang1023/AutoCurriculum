"""A hard exit and byte-exact restoration on the excluded PT01 practice data.

Run with tools/replication_verify.py --pilot. The controller blocks on a single
worker and receives an in-memory copy through a pipe. No record is written to
disk. The worker owns the project lock and exits without Python cleanup.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from types import SimpleNamespace

from autocurriculum.adapt.batches import check_rows
from autocurriculum.adapt.transcript import inspect as inspect_transcript
from autocurriculum.codec import canonical, fingerprint
from autocurriculum.replication.enrollment import ARMS, require
from autocurriculum.replication.practice import decode_pair
from autocurriculum.replication.protocol import Budget, Study, configuration
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from autocurriculum.support.registry import assignment
from autocurriculum.support.workflow import practice


ROOT = Path(__file__).resolve().parents[1]


def inputs(study):
    spec = study.plan["sample"]["pilot"]
    require(spec["eligible"] is False and spec["role_for_timing"] == "dev", "wrong pilot")
    pair = ("PT01", *spec["seeds"])
    cfg = configuration(study.original, ARMS)
    return cfg, pair, assignment("PT01", spec["split"])


def capture(study, reference):
    cfg, pair, pools = inputs(study)
    wire = []
    seals = []

    def inspect(job, raw, row, donor):
        wire.append(canonical([job, raw, donor, row]))
        seals.append(fingerprint([job, raw, donor]))

    rows, times, extras = practice(SimpleNamespace(cfg=cfg), pair, pools["train"],
                                   study.timer.check, reference=reference, watch=inspect)
    check_rows(cfg, pair, rows)
    require(len(wire) == len(times) == 4 and not extras, "incomplete pilot")
    # Prefix-free across adjacent records, canonical JSON cannot contain a literal newline.
    return b"\n".join(wire), rows, seals, times


def worker(start, minutes):
    timer = Budget(minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            study = Study.open(timer)
            data, _, _, _ = capture(study, False)
            require(len(data) <= 16*1024*1024, "unexpected engineering data size")
            timer.check()
        meta = canonical(dict(program=study.identity.hex(), seconds=monotonic()-start,
                              maximum=timer.max_elapsed, peak=working_set_peak(),
                              size=len(data), sha=sha256(data).hexdigest()))
        output = sys.stdout.buffer
        output.write(meta+b"\n")
        output.write(data)
        output.flush()
        os._exit(73)


def interrupted(start, minutes):
    code = ("from tools.replication_pilot import worker; import sys;"
            "worker(float(sys.argv[1]), float(sys.argv[2]))")
    if (ROOT / "STOP_REQUESTED").exists():
        raise Pause("STOP_REQUESTED preserved")
    if not 0 < minutes < float("inf"):
        raise ValueError("minutes must be finite and positive")
    result = subprocess.run([sys.executable, "-S", "-B", "-c", code, str(start), str(minutes)],
                            capture_output=True, timeout=min(145, 60*minutes+1), cwd=ROOT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if (ROOT / "STOP_REQUESTED").exists():
        raise Pause("STOP_REQUESTED preserved")
    if result.returncode != 73:
        raise ValueError("pilot failed before controlled exit " + result.stderr.decode("utf8", "replace"))
    header, data = result.stdout.split(b"\n", 1)
    meta = json.loads(header)
    require(len(data) == meta["size"] and sha256(data).hexdigest() == meta["sha"],
            "incomplete interrupted practice data")
    return meta, data


def faults(study, wire):
    """Damage in-memory copies of actual pilot histories. No additional acting student."""
    cfg, _, roles = inputs(study)
    tasks = roles["train"]
    lines = wire.split(b"\n")
    for line in lines:
        with study.timer.batch():
            job, raw, donor, row = json.loads(line)
            proof, _ = inspect_transcript(cfg, job, tasks, raw, donor, study.timer.check)
            require(fingerprint(proof) == row["audit"], "unchanged pilot rejected")
    controls = ("proposal", "thrust", "ending", "snapshot", "shared_seed", "paid_step",
                "donor_A", "donor_B")
    for field in controls:
        with study.timer.batch():
            index = {"donor_A": 3, "donor_B": 2}.get(field, 0)
            job, raw, donor, _ = json.loads(lines[index])
            first = raw["records"][0]
            if field == "proposal":
                first[1] = (first[1]+1) % len(tasks[first[0]])
            elif field == "thrust":
                first[2] = "3"+first[2][1:]
            elif field == "ending":
                first[3] = ""
            elif field == "snapshot":
                raw["snapshots"][1]["q"][0][3] += 1
            elif field == "shared_seed":
                job[3] = job[4]
            elif field == "paid_step":
                raw["records"][-1][2] = raw["records"][-1][2][:-1]
            else:
                donor[0][1] = (donor[0][1]+1) % len(tasks[donor[0][0]])
            try:
                inspect_transcript(cfg, job, tasks, raw, donor, study.timer.check)
            except ValueError as error:
                print("Detected", field, str(error))
            else:
                raise ValueError("unnoticed engineering fault " + field)


def compare(study, before):
    meta, expected = before
    require(meta["program"] == study.identity.hex(), "pilot program changed")
    with study.timer.batch():
        data, _, _, _ = capture(study, False)
        require(data == expected, "recovered practice bytes differ")
    with study.timer.batch():
        data, rows, seals, _ = capture(study, True)
        require(data == expected, "reference practice bytes differ")
    with study.timer.batch():
        cfg, group, pools = inputs(study)
        restored, _, proof = decode_pair(cfg, group, pools["train"], study.timer.check)
        require(restored == rows and seals == proof, "1150 program changed the transcript or policies")
    faults(study, expected)
    print("Exited 73, restored original bytes, checked reference and 1150 digests.", meta)
    return rows
