"""Check prospective ranks from development logs without freezing a shortlist."""
import argparse
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.runtime import exclusive
from autocurriculum.support.design import prepare
from autocurriculum.support.ranking import discovery, entry, fuel_score, fraction_rows, rank
from autocurriculum.support.registry import registered
from autocurriculum.support.results import summarize


def compare(timer, kind):
    plan, _, _ = registered(timer.root)
    base = summarize(timer, prepare(timer, plan["baseline"]), verbose=False)
    entries, _, _ = discovery(timer, plan, kind)
    if kind == "fuel":
        for tag in ("clock", "empirical"):
            print(tag, "score", float(fuel_score(fraction_rows(base, tag))))
    else:
        for section in ("table", "fractions"):
            base[section].update(live=base[section]["prior"], peer=base[section]["donor"])
        base["match"]["live"] = base["match"]["prior"]
        reference = entry(plan, kind, "1023", base, base)
        print("1023 score", float(Fraction(reference["score"])), reference["matched"])
    for e in rank(entries):
        print(e["id"], f"{float(Fraction(e['score'])):.8f}",
              *[f"{e[k]:.6f}" for k in ("area", "end", "firm", "path")],
              "burn", e["burn"], "strict", e["errors"].get("strict", 0),
              *(["adequate", e["matched"], "gap", round(e["maximum_gap"], 5),
                 "peer", [round(d*100, 5) for d in list(e["peer"].values())[1:]],
                 "clock", [round(d*100, 5) for d in list(e["fixed"].values())[1:]]]
                if kind == "teacher" else []))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind", choices=("fuel", "teacher"))
    args = p.parse_args()
    with exclusive(ROOT):
        tm = SeriesBudget(5, ROOT, allow_acceptance=True)
        tm.between()
        compare(tm, args.kind)
