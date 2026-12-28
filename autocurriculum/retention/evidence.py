"""Rebuild derived evidence by streaming old policies through the sealed calculation."""
from time import monotonic

from ..codec import fingerprint
from ..orders.inputs import Panel
from ..orders.paired import WEIGHTS
from ..runtime import checkpoint, working_set_peak
from .cases import explain, link
from .diagnostics import Diagnostics
from .grid import Grid
from .protocol import FRAMES, SC, SH, SIZES, require
from .statistics import AREA_FACTOR, PAIRS, PEOPLE, integrated, point, summary
from .stream import compute
from .subsets import OrderSets
from .timing import decompose
from .uncertainty import examine

REPORT_MINUTES = 160


def bucket_series(store, result):
    records = store.all()
    out = []
    for b, width in enumerate(SIZES):
        launches = PEOPLE*width
        by_split = [[frame[b] for frame in records[name].frames] for name in SH]
        curves = [point(items, launches) for items in zip(*by_split, strict=True)]
        require(curves[-1] == result["buckets"][b], "endpoint bucket mismatch")
        areas = point([integrated(seq) for seq in by_split], AREA_FACTOR*launches)
        out.append(dict(bucket=b+1, width=width, curves=curves, areas=areas))
    for summed, items in [(result["areas"], [x["areas"] for x in out]),
                          *((row, [x["curves"][t] for x in out])
                            for t, row in enumerate(result["curves"]))]:
        for key in PAIRS:
            for field in ("a", "b", "a_only", "b_only", "both", "neither", "delta", "denominator"):
                value = sum(w*r[key][field] for w, r in zip(WEIGHTS, items, strict=True))
                require(value == summed[key][field], "bucket aggregation does not reproduce " + key)
    return out


def checked_examples(archive, detail, orders):
    selected = detail["examples"]
    if orders.challenge:
        selected["challenge"] = orders.challenge
    for key, label in (("J", "exception"), ("S", "suffix_exception")):
        row = next((r for r in detail["subsets"]["rows"] if r["arm"] in ("live", "peer")
                    and r["metric"] == key and r["scope"] == "both" and r["first_210"]), None)
        if row:
            selected[label] = row["first_210"]
    sources, checks = {}, {}
    for label, item in selected.items():
        with archive.timer.batch():
            name = item["split"][:2]
            if name not in sources:
                sources[name] = Panel(archive.timer, name)
            case = explain(archive, item, sources[name])
            arm = case["series"][item["arm"]]
            t = item["frame"]
            if label.endswith(("help", "harm")) or label == "challenge":
                expected = [0, 1] if label.endswith("harm") else [1, 0]
                require([case["series"][a]["J"][t] for a in case["arms"]] == expected,
                        "incorrect terminal example " + label)
            if label in ("lost", "recovered"):
                require(arm["last_loss"] == t and (arm["durable"] is None) == (label == "lost"),
                        "wrong loss example")
            if label.endswith("exception"):
                require(arm["masks"][t] & 32 and not arm["J"][t], "210 exception missing")
            if label.startswith("skipped_"):
                stride = int(label.split("_")[1])
                u = item["evaluated"]
                require(u < t and u % stride == 0 and t % stride != 0 and not arm["J"][t]
                        and all(arm["J"][u::stride]) and not arm["S"][u],
                        "missing checkpoint-thinning witness")
            checks[label] = dict(link=link(item), steps=FRAMES[t], sha256=fingerprint(case),
                                 first_between=case["first_between"], focus=item["arm"],
                                 first_selected=arm["first_selected"], first_order=arm["first_order"],
                                 last_loss=arm["last_loss"], durable=arm["durable"],
                                 masks={a: case["series"][a]["masks"][t] for a in case["arms"]})
    return checks


def detailed(archive, store, action="report"):
    timer = archive.timer
    result = summary(archive, store)
    empirical = examine(result, timer)
    diagnostics, orders, grid = Diagnostics(), OrderSets(), Grid()

    def visit(*position):
        diagnostics.observe(*position)
        orders.observe(*position)
        grid.observe(*position)

    for panel, keys, observer in (("SH", SH, visit), ("SC", SC, orders.observe)):
        with timer.batch():
            source = Panel(timer, panel)
            require(tuple(source.splits) == keys, "incomplete launch panel")
        for name in keys:
            before = monotonic()
            check = compute(source, name, archive, observer)
            with timer.batch():
                store.compare(check)
                n = (SH + SC).index(name)+1
                print("checked", name, f"{n}/{len(SH + SC)}", "seconds", round(monotonic()-before, 3),
                      "peak", working_set_peak(), flush=True)
                cmd = f"python run.py retention {action} --minutes {REPORT_MINUTES}"
                checkpoint(timer.root, cmd, "1149", "diagnostics " + name, n, len(SH + SC))
    detail, students, coordinates, samples = diagnostics.finish(
        timer, result, archive.plan["exploratory"])
    with timer.batch():
        detail.update(subsets=orders.finish(result), empirical=empirical)
        detail["bucket_series"] = bucket_series(store, result)
        detail["timing"] = decompose(result, detail)
        detail["grid"] = grid.finish(result)
        for row in detail["grid"]:
            witness = row["arms"]["live"]["example"]
            if witness:
                detail["examples"]["skipped_"+str(row["stride"])] = witness
    detail["case_checks"] = checked_examples(archive, detail, orders)
    with timer.batch():
        proof = {"summary": fingerprint(result), "diagnostics": fingerprint(detail),
                 "students": fingerprint(students), "coordinates": fingerprint(coordinates),
                 "sparse": fingerprint(samples)}
        publication = dict(schema=1, study="1149", summary=result, diagnostics=detail, digests=proof)
        return publication, students, coordinates, samples
