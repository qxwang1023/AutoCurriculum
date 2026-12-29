"""Validate the reconstruction method against the full stored historical SH evidence.

This check never enrolls NH students. Use an inclusive range of historical
splits for a short test, or --all to verify live, peer and clock on all 36.
"""
import argparse
from base64 import b64decode
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import sys
from time import monotonic
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.codec import canonical, fingerprint, hash_file, read_json
from autocurriculum.orders.inputs import Panel
from autocurriculum.practice.decode import fuel_key
from autocurriculum.precision.run import label
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.flights import ROW, flight_grid
from autocurriculum.replication.practice import matching, reconstruct
from autocurriculum.replication.protocol import Budget, Study
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.support.codec import separate
from autocurriculum.support.records import proof
from autocurriculum.support.workflow import load

SH = tuple(f"SH{j:02}" for j in range(1, 37))
ARMS = ("live", "peer", "clock")


def raw(text):
    return zlib.decompress(b64decode(text, validate=True))


def compare_training(panel, name, records):
    """The original 1142 envelope binds the full transcript and the decoded masks."""
    for group in panel.jobs[name]:
        with panel.timer.batch():
            rows, _, packed = load(panel.ctx, group, panel.lock["files"][label(group)])
            policies = separate(packed["stream"], len(rows))
            for original, text in zip(rows, policies, strict=True):
                method, seed = original["method"], original["seed"]
                if method in ARMS:
                    rebuilt = records[method][seed]
                    require(original["digest"] == proof(rebuilt), "history mismatch in " + name)
                    require(raw(rebuilt["policy"]) == raw(text), "policy differs in " + name)
                    for key in ("draws", "paid", "wins", "cut", "distinct", "explored", "reasons"):
                        require(original[key] == rebuilt[key], "practice detail " + key)


def compare_flights(panel, name, records, index):
    with panel.timer.batch():
        starts = tuple(x for group in panel.starts(name) for x in group)
        grouping = fuel_key(panel.ctx.cfg["arms"]["live"]["fuel"])
        binary = (ROOT / "runs/1149" / (name + ".bin")).read_bytes()
        require(sha256(binary).hexdigest() == index["files"][name]
                and binary[:8] == b"R149"+name.encode("ascii"), "changed historical receipt")
    stream = sha256()
    for student in panel.splits[name]:
        with panel.timer.batch():
            for method in ARMS:
                student_row = records[method][student]
                table = flight_grid(student_row["policy"], grouping, starts, panel.timer.check)
                stream.update(canonical([name, student, method]))
                for frame in table:
                    stream.update(ROW.pack(*frame))
    require(stream.digest() == binary[40:72], "different 032 outcome stream in " + name)
    return stream.hexdigest()


def verify(timer, names):
    with timer.batch():
        current = Study.open(timer)
        panel = Panel(timer, "SH")
        old = replace(current, panel={name: panel.ctx.data["splits"][name] for name in SH})
        require(panel.ctx.cfg == current.original, "1142 pedagogy changed")
        index = read_json(ROOT / "runs/1149/index.json")
        source = ROOT / "report/orders.json"
        expected = read_json(ROOT / "versions/032/manifest.json")["outputs"]
        require(hash_file(source) == expected["report/orders.json"], "changed practice table")
        practice = read_json(source)["analysis"]["practice"]
    keep = {m: [] for m in ARMS}
    locks = {}
    for name in names:
        t = monotonic()
        primary = reconstruct(old, name)
        fixed = reconstruct(old, name, clock=True)
        rows = {**primary.rows, **fixed.rows}
        lookup = {m: {r["seed"]: r for r in rows[m]} for m in ARMS}
        compare_training(panel, name, lookup)
        locks[name] = compare_flights(panel, name, lookup, index)
        with timer.batch():
            for method, group in rows.items():
                keep[method].extend(group)
            for control in ARMS[1:]:
                matched, _ = matching(rows["live"], rows[control], old.plan["match"],
                                      clock=control == "clock")
                require(matched.passes(old.plan["match"]) ==
                        practice["live-"+control]["by_split"][SH.index(name)], "wrong practice gate")
            costs = [sum(x) for x in zip(*primary.costs, *fixed.costs, strict=True)]
            print(name, "60 histories, 1,260 frames and all ordered flights", locks[name],
                  "train / teacher / audited", *(round(x, 5) for x in costs),
                  "wall", round(monotonic()-t, 3), "s", flush=True)
    if tuple(names) == SH:
        with timer.batch():
            for control in ARMS[1:]:
                gate, _ = matching(keep["live"], keep[control], old.plan["match"],
                                   clock=control == "clock")
                previous = practice["live-"+control]
                values = [previous[m][k] for m in ("draw", "step") for k in ("mean_tv", "max_gap")]
                if control == "peer":
                    values.extend(previous["peer"][k] for k in ("overlap", "task_tv"))
                require(gate.values() == tuple(values), "changed pooled practice gate")
                print(control, "pooled practice", gate.values())
    n = 60*len(locks)
    print("Reproduced", n, "historical histories,", n*40000, "verification steps,",
          355*n*21*16, "flights. No new enrollment. Stream index", fingerprint(locks))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=120)
    p.add_argument("--all", action="store_true")
    p.add_argument("--first", choices=SH)
    p.add_argument("--last", choices=SH)
    args = p.parse_args()
    first = args.first or SH[0]
    last = args.last or first
    if (args.all and (args.first or args.last)) or first > last:
        p.error("choose --all or an ordered range")
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        verify(timer, SH if args.all else SH[SH.index(first):SH.index(last)+1])
    print("Elapsed", round(monotonic()-start, 3), "s. Longest", round(timer.max_elapsed, 3),
          "s. Batches", timer.batches, "peak bytes", working_set_peak())


if __name__ == "__main__":
    main()
