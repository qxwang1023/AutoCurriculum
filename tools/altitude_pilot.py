"""Size a full two-arm reconstruction on excluded PT01. No high-grid or NH outcomes."""

import argparse
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic
from types import MappingProxyType

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.grid import viable_actions
from autocurriculum.altitude.reverse import search
from autocurriculum.codec import canonical, fingerprint
from autocurriculum.orders.flight import TABLES, fly
from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.flights import flight_grid
from autocurriculum.replication.practice import decode_pair
from autocurriculum.replication.protocol import Budget, ORDERS, Study
from autocurriculum.retention.flight import six
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.world import step
from tools.replication_pilot import capture, inputs


def hand_example(mapping, reverse):
    """All table rows in this example are constructed by hand, with no learned policy."""
    cell = (24, -4, 10)
    good = (1, 0, 1, 2, 2, 2, 2)
    states = (cell, (20, -4, 9), (15, -5, 9), (10, -5, 8), (6, -4, 6),
              (3, -3, 4), (1, -2, 2), (0, -1, 0))
    rows = {}
    for j, a in enumerate(good):
        start = states[j]
        h, v, f = start
        rows[h, v, mapping(h, v, f)] = 6 if not j else 1 << a
        after, _, outcome = step(start, a, 24-j)
        require(after == states[j+1] and outcome == ("soft" if j == 6 else ""), "hand flight")
    frozen = Policy(mapping, MappingProxyType(rows))
    marks, times = 0, []
    for i, order in enumerate(ORDERS):
        flight = fly(frozen, cell, TABLES["both", order])
        lost = loss(flight, reverse)
        if flight.landed:
            require(tuple(flight.actions) == good and lost is None, "unexpected successful path")
            marks |= 1 << i
        times.append(lost)
    require(marks == 13 and times == [None, 1, None, None, 1, 1], "wrong tie priority or loss")
    require(step(cell, 2, 24).state == (21, -3, 8)
            and not reverse.mask((21, -3, 8), 23), "unrecoverable first choice")
    # Even with the same safe first command, a bad second one loses a different tick.
    rows = dict(rows)
    rows[20, -4, mapping(20, -4, 9)] = 2
    late = fly(Policy(mapping, MappingProxyType(rows)), cell, TABLES["both", "012"])
    require(loss(late, reverse) == 2 and not late.landed, "wrong late loss")
    return dict(start=cell, success_actions=good, success_mask=marks,
                first_loss=times, alternative_loss_tick=2)


def loss(flight, graph):
    """One first loss for a failed order, none for a successful order."""
    loss_tick = None
    for tick, state, mask, action in flight.positions():
        left = 25 - tick
        feasible = graph.mask(state, left)
        require(feasible == viable_actions(state, left), "different continuation masks")
        if loss_tick is None:
            require(feasible, "path became infeasible without a loss")
            if not feasible & (1 << action):
                loss_tick = tick
        else:
            require(not feasible, "a lost continuation became feasible again")
    require((loss_tick is None) == flight.landed, "viability and contact disagree")
    return loss_tick


def run(timer):
    with timer.batch():
        study = Study.open(timer)
        cfg, pair, pools = inputs(study)
        require(set(pair[1:]).isdisjoint(x for row in study.panel.values() for x in row["seeds"]),
                "pilot subject in evaluation")
        mapping = fuel_key(cfg["arms"]["live"]["fuel"])
        reverse = search(timer.check)
        print("Hand check", hand_example(mapping, reverse))
        print("Excluded pair", pair, "practice and dev only", study.identity.hex(), flush=True)
    with timer.batch():
        base = monotonic()
        wire, rows, seals, _ = capture(study, False)
        fast = monotonic() - base
        print("Decoded 160000 pilot steps in", round(fast, 3), "s, wire", len(wire),
              "SHA256", sha256(wire).hexdigest(), flush=True)
    with timer.batch():
        base = monotonic()
        other, _, new_seals = decode_pair(cfg, pair, pools["train"], timer.check, reference=True)
        reference = monotonic() - base
        require(canonical(rows) == canonical(other) and seals == new_seals, "reference pilot")
        print("Verified 160000 pilot steps in", round(reference, 3), "s, rows", fingerprint(rows), flush=True)
    starts = tuple(s for bucket in pools["dev"] for s in bucket)
    old_time = replay_time = ticks = 0
    require(len(starts) == 355 and len(rows) == 4, "incorrect pilot size")
    for row in rows:
        with timer.batch():
            base = monotonic()
            table = flight_grid(row["policy"], mapping, starts, timer.check)
            old_time += monotonic() - base
        with timer.batch():
            base = monotonic()
            policy = Policy(mapping, checked_frames(row["policy"], timer.check)[-1])
            for j, start in enumerate(starts):
                if j % 64 == 0:
                    timer.check()
                word = 0
                for k, order in enumerate(ORDERS):
                    path = fly(policy, start, TABLES["both", order])
                    loss(path, reverse)
                    ticks += len(path.actions)
                    word |= path.landed << k
                require(word == six(table[-1][j]), "six-order mismatch in engineering run")
            replay_time += monotonic() - base
    print("355 dev launches, 21 frames, 16 rules, 477120 logical flights in", round(old_time, 3), "s")
    print("Direct six orders with loss verification", 4 * 355 * 6, "flights", ticks, "actions in",
          round(replay_time, 3), "s")
    print("Engineering steps 320000. Added study steps 0. New grid grades 0.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=8)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, ROOT, start=start)
    with exclusive(ROOT):
        timer.begin()
        run(timer)
    print("Wall", round(monotonic() - start, 3), "s, max batch", round(timer.max_elapsed, 3),
          "s, peak", working_set_peak(), "B")


if __name__ == "__main__":
    main()
