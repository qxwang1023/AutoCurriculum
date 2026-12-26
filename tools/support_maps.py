"""Fit candidate boundaries to the original completed LD training flights."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.fit import collect_training, old_boundary
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import atomic, fingerprint, read_json
from autocurriculum.runtime import exclusive

TRIALS = {
    "1102": ("1011", "Can a second observed reserve support a sparse lower row?",
             "Move the nearest recorded successful upper reserve into the lower row when it "
             "contains just one successful reserve. Move by one level at most."),
}


def recorded(stats):
    """Record support from any past success, independently of the action taken."""
    result = {}
    for (h, v, f), counts in stats.items():
        wins = sum(counts[1::4])
        if wins:
            result.setdefault((h, v), {})[f] = wins
    return result


def widen(cuts, stats, width=1):
    """Move the boundary only if the immediate neighbor had an observed landing."""
    changes = dict(cuts)
    for key, wins in recorded(stats).items():
        q = cuts.get(key, old_boundary(*key))
        if sum(f < q for f in wins) == 1 and q in wins:
            changes[key] = min(25, q+width)
    return changes


def make(number, stats):
    base = read_json(ROOT / "configs/adapt/1011.json")["fuel"]
    evidence = fingerprint([[*k, *stats[k]] for k in sorted(stats)])
    if evidence != base["evidence"]:
        raise ValueError("training evidence changed")
    cuts = {(h, v): q for h, v, q in base["cuts"]}
    if number == "1102":
        updated = widen(cuts, stats)
    else:
        raise ValueError("unknown fuel candidate")
    selected = [[*k, q] for k, q in sorted(updated.items()) if q != old_boundary(*k)]
    spec = dict(kind="empirical", cuts=selected, evidence=evidence)
    parent, hypothesis, change = TRIALS[number]
    return dict(id=number, parent=parent, hypothesis=hypothesis, change=change, fuel=spec)


def main(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("number", choices=list(TRIALS), nargs="+")
    p.add_argument("--create", action="store_true", help="save a new candidate before its first trial")
    args = p.parse_args(argv)
    tm = SeriesBudget(4, ROOT, allow_acceptance=not args.create)
    with exclusive(ROOT):
        tm.between()
        evidence = collect_training(tm)
        for number in args.number:
            tm.between()
            spec = make(number, evidence)
            path = ROOT / "configs/support" / (number+".json")
            if args.create and not path.exists():
                if (ROOT / "runs" / number).exists() or (ROOT / "runs/1140/shortlist.json").exists():
                    raise ValueError("fuel development frozen")
                atomic(path, (json.dumps(spec, ensure_ascii=False, indent=2)+"\n").encode("utf8"))
            if read_json(path) != spec:
                raise ValueError("fuel specification differs from its training records")
            cuts = {(h, v): q for h, v, q in spec["fuel"]["cuts"]}
            print(number, "changes to 089", len(cuts), "thresholds at 14 and 15",
                  [cuts.get((h, -4), old_boundary(h, -4)) for h in (14, 15)], fingerprint(spec))


if __name__ == "__main__":
    main(sys.argv[1:])
