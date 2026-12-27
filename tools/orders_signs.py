"""Check sign existence against the exact conditional lottery laws, including split ties."""
import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure
from tools.orders_spread import SH

LABELS = ("SH", *(f"SH{i:02}" for i in range(1,37)))
KEYS = {(name,contrast) for name in LABELS for contrast in SH}


def present(token):
    # pretty() prints exact 0 and 1 as integers. Small complements use 1-x.
    if token in ("0","1"):
        return token
    v = Decimal(token.removeprefix("1-"))
    ensure(v.is_finite() and 0 < v < 1, "invalid probability")
    return "1"


def read_signs(stream, law):
    observed = {}
    for row in stream:
        cells = row.split()
        if len(cells) < 4 or cells[0] not in LABELS:
            continue
        if law and cells[2:4] == ["sign", "probabilities"]:
            ensure(cells[4:8] == ["+","0","-","matched"] and cells[11] == "independent"
                   and len(cells) == 15, "incomplete sign probabilities")
            values = ["".join(present(x) for x in sample) for sample in (cells[8:11], cells[12:15])]
        elif not law and cells[2] == "attainable":
            ensure(cells[3:5] == ["+0-","matched"] and cells[6] == "independent", "support log")
            values = [cells[5], cells[7]]
        else:
            continue
        key = tuple(cells[:2])
        ensure(key in KEYS and key not in observed, "duplicated query")
        ensure(all(len(v) == 3 and set(v) <= {"1","0"} and "1" in v for v in values),
               "invalid probability indicator")
        ensure(all(x<=y for x,y in zip(*values,strict=True)), "impossible loss of free support")
        observed[key] = tuple(values)
    return observed


def collect(path, law):
    source = Path(path).resolve(strict=True)
    ensure(source.is_relative_to(ROOT) and source.is_file() and source.stat().st_size < 1_000_000,
           "expected a local detail log")
    with source.open(encoding="utf-8-sig") as stream:
        answer = read_signs(stream, law)
    ensure(answer.keys() == KEYS, "incomplete split output")
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("laws", help="stdout of orders_coupling.py --detail")
    parser.add_argument("support", help="stdout of orders_pairs.py --direct --detail")
    args = parser.parse_args()
    timer = ReplayBudget(2, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            laws = collect(args.laws, True)
            bounds = collect(args.support, False)
            for k,v in laws.items():
                ensure(v == bounds[k], f"support inconsistency {k}")
            for contrast in SH:
                print(contrast,"all and split histograms",bounds["SH",contrast],
                      dict(Counter(bounds[n,contrast] for n in LABELS[1:])))
            print("Rows",len(laws),"independent sign checks",6*len(laws))
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__ == "__main__":
    main()
