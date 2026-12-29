"""UTF-8 exports of the derived measures. Preserve integer numerators and exact signs."""
from csv import writer
from io import StringIO
from math import isfinite

from .blocks import KEYS, SCOPES
from .enrollment import ARMS, NAMES, WIDTHS, require
from .patterns import AREA, EVENTS
from .protocol import FRAMES, ORDERS
from .statistics import DEN, PERSON, SPLIT, WEIGHTS, signs

MATCH = ("draw_tv", "draw_gap", "step_tv", "step_gap", "overlap", "task_tv")
MEASURES = ("early", "final", "area_J", "area_S", "B5", "worst", "decline")
SIDES = ("live", "peer", "clock")
WINS = ("wins", "ties", "losses")


def cell(x):
    if x is None:
        return ""
    if type(x) is bool:
        return int(x)
    if type(x) is int or type(x) is float and isfinite(x):
        return x
    require(type(x) is str and x.isascii() and all(32 <= ord(c) < 127 for c in x)
            and not x.lstrip().startswith(("=", "+", "-", "@")), "invalid CSV field")
    return x


def csv(rows, guard):
    it = iter(rows)
    header = next(it)
    require(header and len(header) == len(set(header)) and all(x.isidentifier() for x in header),
            "invalid table columns")
    text = StringIO(newline="")
    put = writer(text, lineterminator="\n").writerow
    put(header)
    count = 0
    for row in it:
        if count % 128 == 0:
            guard()
        require(len(row) == len(header), "unexpected row size")
        put([cell(x) for x in row])
        count += 1
    require(count > 0, "empty table")
    return text.getvalue().encode("utf8")


def panels(summary):
    yield "NH", "peer", summary["analysis"]
    if summary["clock"] is not None:
        yield "NH", "clock", summary["clock"]["analysis"]


def paired_columns():
    return ["live", "control", "delta", "denominator", *WINS,
            *(f"delta_{i+1:02}" for i in range(len(NAMES)))]


def paired(row):
    require(row["delta"] == row["a"]-row["b"] == sum(row["split"])
            and row["signs"] == signs(row["split"]), "unpaired contrast")
    return [row["a"], row["b"], row["delta"], row["denominator"], *row["signs"], *row["split"]]


def curves(bundle):
    """Two distinct samples. The split suffix denotes position within that sample only."""
    yield ["panel", "other", "steps", "measure", *paired_columns()]
    summary = bundle.summary
    for panel, control, source in [("SH", "peer", summary["historical"]), *panels(summary)]:
        for step, row in zip(FRAMES, source["curves"], strict=True):
            require(row["steps"] == step, "incorrect time grid")
            for metric in ("J", "S"):
                yield [panel, control, step, metric, *paired(row[metric])]
        for metric in ("J", "S"):
            yield [panel, control, None, "area_"+metric, *paired(source["areas"][metric])]


def splits(bundle):
    yield ["split", "live", "peer", "delta", "denominator", "early_delta", "area_S_delta",
           "area_denominator", *("student_"+k for k in WINS), "matched", *MATCH]
    analysis = bundle.summary["analysis"]
    for i, (name, row) in enumerate(zip(NAMES, bundle.summary["primary"]["rows"], strict=True)):
        require(row["split"] == name and row["delta"] == row["live"]-row["peer"]
                == analysis["curves"][-1]["J"]["split"][i], "incorrect split")
        yield [name, row["live"], row["peer"], row["delta"], SPLIT,
               analysis["curves"][3]["J"]["split"][i], analysis["areas"]["S"]["split"][i],
               SPLIT*AREA, *row["signs"], row["matched"], *(row["gate"][k] for k in MATCH)]


def students(bundle):
    arms = SIDES if bundle.summary["clock"] is not None else ARMS
    fields = (*MEASURES, "first_three_steps")
    yield ["split", "member", "seed", "dyad", "partner", "denominator", "area_denominator",
           *(arm+"_"+key for arm in arms for key in fields)]
    require(len(bundle.members) == len({m["seed"] for m in bundle.members}) == 720, "missing learners")
    for i, item in enumerate(bundle.members):
        other = bundle.members[i ^ 1]
        require(item["split"] == other["split"] == NAMES[i//20] and item["member"] == 1+i % 20
                and item["dyad"] == other["dyad"] == 1+i % 20//2, "student order")
        row = [item["split"], item["member"], item["seed"], item["dyad"], other["seed"], PERSON, AREA*PERSON]
        for arm in arms:
            values = item[arm]
            row.extend(values[k] for k in MEASURES)
            t = values["first_three"]
            row.append("unattained" if t is None else FRAMES[t])
        yield row


def buckets(bundle):
    yield ["panel", "other", "bucket", "width", "measure", *paired_columns()]
    for panel, control, source in panels(bundle.summary):
        for n, item in zip(WIDTHS, source["buckets"], strict=True):
            require(n == item["width"], "incorrect bucket width")
            for key in KEYS:
                yield [panel, control, item["bucket"], n, key, *paired(item[key])]


def orders(bundle):
    yield ["panel", "other", "steps", "scope", "priority", "rank", *paired_columns()]
    for panel, control, source in panels(bundle.summary):
        for section in source["margins"]:
            for scope in SCOPES:
                items = section["scopes"][scope]
                address = [panel, control, section["steps"], scope]
                for label, rank, row in zip(ORDERS, items["rank"], items["orders"], strict=True):
                    require(label == row["order"], "wrong priority")
                    yield [*address, label, rank, *paired(row)]
                yield [*address, "all_six", None, *paired(items["joint"])]


def events(bundle):
    yield ["panel", "arm", "event", "slots", "all_slots", "units", "denominator",
           *("B"+str(j) for j in range(1, 6))]
    s = bundle.summary
    for panel, data in (("SH", s["historical"]["events"]), ("NH", s["analysis"]["events"])):
        for arm in ARMS:
            for key in EVENTS:
                yield event_row(panel, arm, key, data[arm][key])
    if s["clock"] is not None:
        for key in EVENTS:
            yield event_row("NH", "clock", key, s["clock"]["analysis"]["events"]["clock"][key])


def event_row(panel, arm, key, item):
    buckets = item["by_bucket"]
    require(sum(buckets) == item["total"] and item["units"] ==
            sum(x*w for x, w in zip(buckets, WEIGHTS, strict=True)), "wrong event mass")
    return [panel, arm, key, item["total"], 255600, item["units"], DEN, *buckets]


def coordinates(bundle):
    columns = ("contribution", "remaining_delta", "denominator", *WINS, "changed_splits")
    yield ["height", "velocity", "fuel", "bucket", "prior", "copies", "splits", "live_only",
           "peer_only", *(key+"_"+k for key in KEYS for k in columns)]
    require(len(bundle.coordinates) == bundle.summary["overlap"]["distinct"]
            and sum(len(r["splits"]) for r in bundle.coordinates) == 12780, "missing launch")
    for item in bundle.coordinates:
        row = [*item["start"], item["bucket"], item["prior"], len(item["splits"]),
               " ".join(item["splits"]), item["live_only"], item["peer_only"]]
        for key in KEYS:
            claim = item[key]
            row.extend([claim["contribution"], *claim["value"], *claim["signs"], " ".join(claim["changed"])])
        yield row


def omissions(bundle):
    yield ["omitted", "split", "dyad", "seed_1", "seed_2", "measure", "remaining_delta",
           "denominator", *WINS]
    require(len(bundle.omitted) == 36 and len(bundle.dyads) == 360, "incomplete deletion table")
    for level, rows in (("split", bundle.omitted), ("dyad", bundle.dyads)):
        for item in rows:
            for key in KEYS:
                yield [level, item["split"], item.get("dyad"), *item.get("seeds", [None, None]),
                       key, *item[key]["value"], *item[key]["signs"]]


def exposure(bundle):
    yield ["classification", "group", "unit", "shared", "live_only", "peer_only", "neither",
           "delta", "total", "full_denominator", "students", "tail_steps"]
    for category in ("visits", "tape", "member_order"):
        for item in bundle.summary["exposure"][category]:
            for measure, scale in (("slots", 255600), ("mass", DEN)):
                value = item[measure]
                yield [category, item["label"], measure, value["shared"], value["live_only"],
                       value["peer_only"], value["neither"], value["delta"], value["total"],
                       scale, item.get("students"), item.get("tail_steps")]


def cases(bundle):
    """Address and explanation for each selected example. Full steps are in the JSON."""
    yield ["example", "split", "seed", "bucket", "index", "height", "velocity", "fuel", "steps",
           "scope", "arm", "priority", "terminal", "ticks", "strict", "fatal", "first_from_012",
           "first_between", "all_six", "successful_orders"]
    for label, item in sorted(bundle.summary["examples"].items()):
        address = item["selection"]
        for arm in ARMS:
            data = item["arms"][arm]
            for order in ORDERS:
                path = data["paths"][order]
                t = address["frame"]
                yield [label, address["split"], address["seed"], address["bucket"], address["index"],
                       *address["start"], address["step"], address["scope"], arm, order,
                       path["terminal"], len(path["moves"]), path["strict"], path["fatal"],
                       data["relative_to_012"][order], item["first_between"][order], data["J"][t],
                       data["success_count"][t]]


EXPORTS = (splits, curves, students, buckets, orders, events, coordinates, omissions, exposure, cases)
READERS = {"replication_"+f.__name__+".csv": f for f in EXPORTS}


def tables(bundle, timer):
    output = {}
    for name, reader in READERS.items():
        with timer.batch():
            output[name] = csv(reader(bundle), timer.check)
    return output
