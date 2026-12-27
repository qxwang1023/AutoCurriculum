"""Assemble the predefined contrasts after both complete panels have been checked."""
from fractions import Fraction

from ..codec import fingerprint
from .bootstrap import bootstrap
from .exposure import practice
from .flight import RULES
from .inputs import registration
from .paired import (PAIRS, SC_METRICS, SCALE, arm_sums, block, by_scope, describe,
                     indices, pair_table, require)
from .sensitivity import primary_checks

MODULES = ("divergence", "replay", "paired", "bootstrap", "exposure", "sensitivity", "analysis")


def parity(results, baseline):
    require(set(results) == set(baseline), "baseline coverage mismatch")
    for name, block_result in results.items():
        for arm, info in block_result.items():
            if name.startswith("SH"):
                expected = baseline[name]["hits"][arm]
            else:
                orig = baseline[name]["stats"][arm]
                expected = [orig[k] for k in ("h14", "h15", "double", "firm")]
            require(info["hits"][0] == expected, "012 mismatch on " + name + " " + arm)


def comparison(scores, pair, metric=None):
    table = pair_table(scores, pair, metric)
    a, b = (arm_sums(scores, arm, metric) for arm in pair)
    return by_scope(describe(table, a, b))


def mechanism(analysis, flow, pair):
    """First triggering row and the first decision are two distinct decompositions."""
    left, right = pair
    for j, entry in zip(indices("both"), analysis["both"]["rows"], strict=True):
        a, b = flow["SH", left][j], flow["SH", right][j]
        impacts = {k: a[k + "_units"] - b[k + "_units"] for k in ("empty", "tie", "once", "later")}
        require(impacts["empty"] + impacts["tie"] == impacts["once"] + impacts["later"]
                == entry["delta"] - analysis["both"]["d0"], "nonadditive first-step accounting")
        entry["mechanism"] = impacts


def analyze(timer, sources, audit, replay):
    with timer.batch():
        plan = registration(timer.root)
        results = dict(replay.all())
        parity(results, dict(audit.all()))
        sh, sc, flow, counts = block(results)
        require(len(sh) == 36 and len(sc) == 16, "incomplete populations")
    matching = practice(sources["SH"])
    effects = {}
    for pair in PAIRS:
        with timer.batch():
            name = "-".join(pair)
            item = comparison(sh, pair)
            if pair != PAIRS[-1]:
                item["matched"] = matching[name]["adequate"]
            mechanism(item, flow, pair)
            effects[name] = item
    primary = effects["live-peer"]["both"]
    exposure = primary_checks(sources["SH"], results, sh, primary)
    intervals = bootstrap(timer, effects, plan["bootstrap"])
    with timer.batch():
        stress = {field: comparison(sc, PAIRS[-1], k) for k, field in enumerate(SC_METRICS)}
        # Recover the exact known rate and original-order contrast before reporting.
        original = primary["rows"][0]
        require(Fraction(original["a"], 720 * SCALE) == Fraction(2799, 2800)
                and Fraction(original["delta"], 720 * SCALE) == Fraction(190, 126000),
                "historical primary discrepancy")
        return dict(schema=1, study=plan["number"], denominator=720*SCALE,
                    stress_denominator=96, registration=fingerprint(plan),
                    sh=list(sh), sc=list(sc), rules=[list(x) for x in RULES],
                    bootstrap=intervals, effects=effects, pressure=stress,
                    flow={"-".join(k): v for k, v in flow.items()},
                    coverage=exposure, practice=matching,
                    controls={"-".join(k): dict(c) for k, c in counts.items()})


def receipt(result):
    return dict(digest=fingerprint(result), bootstrap=result["bootstrap"],
                joints={k: item["both"]["joint"] for k, item in result["effects"].items()},
                primary={k: result["effects"]["live-peer"]["both"][k]
                         for k in ("d0", "minimum", "maximum", "movement", "lower", "worst",
                                   "reversals", "zero", "deployment", "epsilon", "all_supported")},
                denominator=result["denominator"])


def display(result):
    scale = result["denominator"]
    print("Reanalysis digest", fingerprint(result))
    for pair, item in result["effects"].items():
        print("SH", pair, "all rule changes, percentage points")
        for row in item["both"]["rows"]:
            lo, hi = row["interval"]
            print(row["order"], f"{100*row['delta']/scale:+.7f}",
                  f"[{100*lo/scale:+.7f}, {100*hi/scale:+.7f}]", row["signs"],
                  row["direction"], "first trigger", row["mechanism"])
        print("worst", item["both"]["worst"], item["both"]["deployment"],
              "epsilon", item["both"]["epsilon"], "all supported", item["both"]["all_supported"])
    for key, item in result["pressure"].items():
        print("SC 1104,089 counts", key, [(r["order"], r["a"], r["b"]) for r in item["both"]["rows"]])
    for key, item in result["practice"].items():
        print("Practice", key, "matched", item["adequate"], item["matched_splits"],
              "max paid gap pp", round(100 * item["step"]["max_gap"], 6))
