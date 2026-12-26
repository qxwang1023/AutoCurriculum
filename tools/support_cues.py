"""Reconstruct completed training evidence. Do not access sealed assignments."""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.batches import audited
from autocurriculum.adapt.decoding import row_function
from autocurriculum.adapt.efficient import train
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import atomic
from autocurriculum.precision.run import groups, label
from autocurriculum.runtime import exclusive
from autocurriculum.support.design import prepare
from autocurriculum.support.records import proof
from autocurriculum.support.registry import pools
from autocurriculum.support.workflow import load, locked


def counts(history, tasks, fuel, starts):
    """Count each actual action by row and the shortest succeeding suffix it produced."""
    key = row_function(fuel)
    groups = {(h, v, key(h, v, f)): (h, v, f) for h, v, f in starts}
    out = {s: [[0]*3, [0]*3, [25]*3, [0]*3] for s in starts}
    for b, i, text, result in history["records"]:
        if not result:
            continue
        h, v, f = tasks[b][i]
        for j, char in enumerate(text):
            a = int(char)
            origin = groups.get((h, v, key(h, v, f)))
            if origin is not None:
                visits, wins, shortest, draws = out[origin]
                visits[a] += 1
                if j == 0:
                    draws[a] += 1
                if result == "soft":
                    wins[a] += 1
                    shortest[a] = min(shortest[a], len(text)-j)
            v += a-1
            h += v
            f -= a
    values = {tuple(row[:3]): row[3:] for row in history["snapshots"][-1]["q"]}
    for row, origin in groups.items():
        yield origin, out[origin], values.get(row)


def inspect(timer, ctx, method, trials, starts):
    if ctx.cfg["panel"] != "SD" or ctx.cfg["arms"][method]["mode"] == "yoked":
        raise ValueError("only unexchanged SD histories")
    receipt = locked(ctx)
    arm = ctx.cfg["arms"][method]
    previous = None
    for group in groups(ctx.cfg):
        timer.between()
        name, a, b = group
        if name != previous:
            previous = name
            tasks = pools(timer.root, ctx.data, name, "train")
            dev = pools(timer.root, ctx.data, name, "dev")
            print("Reading training", name, flush=True)
        rows, _, _ = load(ctx, group, receipt["files"][label(group)])
        for seed, partner in [(a, b), (b, a)]:
            expected, = [r for r in rows if r["seed"] == seed and r["method"] == method]
            history, _ = train(ctx.cfg, tasks, method, seed, a, timer.check)
            job = name, seed, method, a, partner
            row, _ = audited(ctx.cfg, job, tasks, history, None, timer.check)
            if proof(row) != expected["digest"]:
                raise ValueError("training evidence changed")
            for point, fields, estimates in counts(history, tasks, arm["fuel"], starts):
                role = "train" if list(point) in tasks[4] else "dev" if list(point) in dev[4] else "excluded"
                if role == "excluded":
                    continue
                best = estimates.index(max(estimates)) if estimates else -1
                trials.append([name, seed, role, *point, best, *(v for series in fields for v in series),
                               *(estimates or [None]*3)])


def main(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run")
    p.add_argument("--method", default="prior")
    p.add_argument("--output", help="relative output location in the project")
    p.add_argument("--minutes", type=float, default=5)
    a = p.parse_args(argv)
    timer = SeriesBudget(a.minutes, ROOT, allow_acceptance=True)
    starts = [(14, -4, 8), (15, -4, 8), (16, -2, 7), (14, -3, 7), (16, -3, 8)]
    rows = []
    with exclusive(ROOT):
        timer.between()
        ctx = prepare(timer, a.run)
        inspect(timer, ctx, a.method, rows, starts)
        for start in starts:
            for role in ("dev", "train"):
                sub = [r for r in rows if r[2] == role and tuple(r[3:6]) == start]
                if sub:
                    print(start, role, len(sub), "greedy", dict(Counter(r[6] for r in sub)),
                          "mean attempts", [round(sum(r[i] for r in sub)/len(sub), 2) for i in range(7, 10)],
                          "coast shortest", sum(r[13] < min(r[14:16]) for r in sub))
        if a.output:
            dst = (ROOT/a.output).resolve()
            if (not dst.is_relative_to(ROOT / "exports") or dst.suffix != ".csv" or dst.exists()):
                raise ValueError("choose a new CSV file under exports")
            buf = io.StringIO()
            writer = csv.writer(buf, lineterminator="\n")
            writer.writerow(["split", "seed", "role", "h", "v", "f", "first"]
                            + [k+str(j) for k in ("tried", "won", "shortest", "draws", "q") for j in range(3)])
            writer.writerows(rows)
            atomic(dst, buf.getvalue().encode("utf8"))


if __name__ == "__main__":
    main(sys.argv[1:])
