"""Fit candidate boundaries to the completed LD and SD clock flights."""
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
from tools.support_evidence import saved

TRIALS = {
    "1102": ("1011", "Can a second observed reserve support a sparse lower row?",
             "Move the nearest recorded successful upper reserve into the lower row when it "
             "contains just one successful reserve. Move by one level at most."),
    "1103": ("1011", "Can low reserves borrow from level four where logging is sparse?",
             "Join levels two or three with the band of level four only if the same unique "
             "shortest move succeeded at both levels, with wins for fewer than half of the "
             "students at that move at the lower level."),
    "1104": ("1103", "Does borrowing also help partially supported low reserves?",
             "Relax the sparsity criterion from fewer than 24 to fewer than 48 winning students. "
             "Keep the shortest logged move and the same donor band."),
    "1105": ("1104", "Does a well-supported boundary need protection from stronger thrusts?",
             "Where a full burn first earns a logged win one level above the boundary, "
             "move the boundary up one if at least 36 of 48 students won there with a "
             "common smaller move and no full burn won there."),
    "1106": ("1104", "Can one adjacent successful donor reduce full burns on descent?",
             "When the boundary had wins only for thrust one and full burns first succeeded "
             "at the next reserve, keep both together below a cutoff moved up by two."),
    "1107": ("1104", "Are the low-fuel gains explained by sparse ascending states alone?",
             "Ablate all links at zero or negative velocity. Keep every ascending link "
             "and all higher fuel cutoffs unchanged."),
    "1108": ("1104", "Are the low reserve gains robust to removing the empirical cutoffs?",
             "Switch all thresholds back to 089. Use the same support test, linking to the "
             "current band of level four at each affected height and velocity."),
    "1109": ("1104", "What do the original coast-specific overrides contribute?",
             "Ablate the coast-specific overrides of 1011 by returning to 1009. Keep the "
             "same borrowing rule for two and three units of remaining fuel."),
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


def fastest(row):
    """Require a unique shortest recorded successful action at this exact reserve."""
    lengths = [x or 25 for x in row[4::5]]
    best = min(lengths)
    return lengths.index(best) if best < 25 and lengths.count(best) == 1 else None


def borrow(cuts, sd, limit=24):
    links = {}
    for (h, v, f), row in sd.items():
        if f not in (2, 3) or (h, v, 4) not in sd:
            continue
        a = fastest(row)
        if (a is not None and row[5*a+3] < limit and
                fastest(sd[h, v, 4]) == a):
            links[h, v, f] = 5 if cuts.get((h, v), old_boundary(h, v)) == 4 else 4
    return links


def protect(cuts, sd, support=36):
    """Isolate a minimum with no recorded full burns when the next level has them."""
    changed = dict(cuts)
    for (h, v, f), row in sd.items():
        if f < 4 or f != cuts.get((h, v), old_boundary(h, v)):
            continue
        above = sd.get((h, v, f+1))
        if (above and above[11] > 0 and not row[11]
                and max(row[3], row[8]) >= support):
            changed[h, v] = f+1
    return changed


def brake(cuts, sd, width=2):
    """Detect success with the middle move only, never consult feasibility."""
    updated = dict(cuts)
    for (h, v, f), row in sd.items():
        if f < 4 or f != cuts.get((h, v), old_boundary(h, v)):
            continue
        above = sd.get((h, v, f+1))
        if above and above[11] and row[6] and not (row[1] or row[11]):
            updated[h, v] = min(25, f+width)
    return updated


def make(number, stats, sd_data=None):
    base = read_json(ROOT / "configs/adapt/1011.json")["fuel"]
    evidence = fingerprint([[*k, *stats[k]] for k in sorted(stats)])
    if evidence != base["evidence"]:
        raise ValueError("training evidence changed")
    cuts = {(h, v): q for h, v, q in base["cuts"]}
    links = {}
    if number == "1102":
        updated = widen(cuts, stats)
    elif number in ("1103", "1104", "1105", "1106", "1107", "1108", "1109"):
        digest, sd = sd_data
        if number == "1108":
            cuts = {}
        elif number == "1109":
            baseline = read_json(ROOT / "configs/adapt/1009.json")["fuel"]
            if baseline["evidence"] != evidence:
                raise ValueError("the ablation must use the same completed LD flights")
            cuts = {(h, v): q for h, v, q in baseline["cuts"]}
        updated, links = cuts, borrow(cuts, sd, 24 if number == "1103" else 48)
        if number == "1105":
            updated = protect(cuts, sd)
        elif number == "1106":
            updated = brake(cuts, sd)
        elif number == "1107":
            links = {k: value for k, value in links.items() if k[1] > 0}
    else:
        raise ValueError("unknown fuel candidate")
    selected = [[*k, q] for k, q in sorted(updated.items()) if q != old_boundary(*k)]
    spec = dict(kind="empirical", cuts=selected, evidence=evidence)
    if links:
        spec.update(kind="neighbor", training=digest, links=[[*k, g] for k, g in sorted(links.items())])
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
        sd_data = saved(tm) if any(n != "1102" for n in args.number) else None
        for number in args.number:
            tm.between()
            spec = make(number, evidence, sd_data)
            path = ROOT / "configs/support" / (number+".json")
            if args.create and not path.exists():
                if (ROOT / "runs" / number).exists() or (ROOT / "runs/1140/shortlist.json").exists():
                    raise ValueError("fuel development frozen")
                atomic(path, (json.dumps(spec, ensure_ascii=False, indent=2)+"\n").encode("utf8"))
            if read_json(path) != spec:
                raise ValueError("fuel specification differs from its training records")
            cuts = {(h, v): q for h, v, q in spec["fuel"]["cuts"]}
            print(number, "changes to 089", len(cuts), "thresholds at 14 and 15",
                  [cuts.get((h, -4), old_boundary(h, -4)) for h in (14, 15)], "links", len(spec["fuel"].get("links", [])), fingerprint(spec))


if __name__ == "__main__":
    main(sys.argv[1:])
