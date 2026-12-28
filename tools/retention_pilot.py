"""Check coverage and time only the first dyad. No analysis output or study writes."""
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import hash_file, read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.extension import MultiFlight
from autocurriculum.orders.flight import RULES, TABLES, fly
from autocurriculum.orders.inputs import Panel, Unknown
from autocurriculum.orders.replay import locations
from autocurriculum.retention.flight import Frame, six
from autocurriculum.runtime import exclusive, working_set_peak


def pilot(timer, panel, spec):
    with timer.batch():
        source = Panel(timer, panel)
        name = next(iter(source.splits))
        job = source.jobs[name][0]
        entries = locations(source.starts(name), panel == "SC")
        starts = tuple(s for _, _, s in entries)
    with timer.batch():
        begin = monotonic()
        count = frames = words = 0
        for member in source.members(job):
            if member.arm not in spec["arms"]:
                continue
            count += 1
            for t, observed in enumerate(member.original["curve"]):
                timer.check()
                outcomes = Frame(member.policy(t)).evaluate(starts)
                if any((outcomes[k] & 1) != int(observed["bits"][b][p])
                       for k, (b, p, _) in enumerate(entries)):
                    raise Unknown("012 failed during timing pilot")
                frames += 1
                words += len(outcomes)
        dt = monotonic() - begin
        if (count != len(spec["arms"]) * 2 or frames != count * 21
                or words != frames * (2 if panel == "SC" else 355)):
            raise Unknown("pilot coverage")
        print(name, "timing only", count, "enrollments", frames, "frames", words,
              "positions", round(dt, 3), "s per dyad, projection",
              round(dt * spec["n"] * (spec["size"] // 2), 2), "s before reductions", flush=True)
    with timer.batch():
        checked = direct = 0
        for member in source.members(job):
            if member.arm not in spec["arms"]:
                continue
            for t in range(21):
                timer.check()
                policy = member.policy(t)
                old, fresh = MultiFlight(policy), Frame(policy)
                for start in starts:
                    word = fresh.land(start)
                    if six(word) != old.land(start):
                        raise Unknown("six-order parity failed during pilot")
                    checked += 1
                    if t in (0, 3, 20):
                        expected = sum(int(fly(policy, start, TABLES[r]).landed) << j
                                       for j, r in enumerate(RULES))
                        if word != expected:
                            raise Unknown("direct replay failed during pilot")
                        direct += len(RULES)
        print(name, "parity only", checked, "six-order masks and", direct, "direct flights")


def main():
    timer = ReplayBudget(10, start=START, allow_acceptance=True)
    with exclusive():
        timer.begin()
        with timer.batch():
            plan = read_json(ROOT/"configs/retention.json")
            for name, digest in plan["inputs"].items():
                timer.check()
                if hash_file(ROOT/name) != digest:
                    raise Unknown("input digest " + name)
        for panel in ("SC", "SH"):
            pilot(timer, panel, plan["panels"][panel])
    print("No persisted estimates. Elapsed", round(monotonic() - START, 3),
          "s, longest batch", round(timer.max_elapsed, 3), "s, peak", working_set_peak())


if __name__ == "__main__":
    main()
