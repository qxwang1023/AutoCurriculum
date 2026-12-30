"""Exact, long-form projections of the released diagnostics. Keep blank cells distinct from zero."""

import csv
from decimal import Decimal, localcontext
from io import StringIO
import re

from ..replication.enrollment import require
from .capacity import ARMS
from .mass import FIELDS, PARTITIONS
from .panels import LABELS, ROSTERS
from .scoring import ORDERS

ESTIMATE = ("denominator", "live", "peer", "delta", "live_percent", "peer_percent", "delta_pp",
            "wins", "ties", "losses", "low", "high", "low_pp", "high_pp", "unavailable")
COUNTS = ("n", "weight", "live", "peer", "live_weight", "peer_weight", "both_zero", "both_zero_weight")


def percent(num, den):
    require(type(num) is type(den) is int and -den <= num <= den and den > 0, "invalid share")
    with localcontext() as ctxt:
        ctxt.prec = max(40, len(str(den)) + 20)
        return format(Decimal(100*num) / den, ".9f")


def line(value):
    if value is None:
        return ""
    require(type(value) in (str, int), "unsupported table value")
    s = str(value)
    require(re.fullmatch(r"[a-zA-Z0-9_./|() -]*", s)
            and (not s.startswith(("-", " ")) or re.fullmatch(r"-[0-9]+(?:\.[0-9]{9})?", s)),
            "unsafe table field")
    return s


def csv_bytes(rows, guard):
    dst = StringIO(newline="")
    writer = csv.writer(dst, lineterminator="\n")
    rows = iter(rows)
    header = next(rows)
    require(header and len(set(header)) == len(header), "duplicate column name")
    writer.writerow(map(line, header))
    n = 0
    for row in rows:
        if n % 128 == 0:
            guard()
        require(len(row) == len(header), "inconsistent table width")
        writer.writerow(map(line, row))
        n += 1
    require(n > 0, "empty projection")
    return dst.getvalue().encode("ascii"), n


def estimate(result):
    if "unavailable" in result:
        require("denominator" not in result and result["unavailable"] in ("empty_bucket", "empty_condition"),
                "unexpected blank estimate")
        return (*([None]*(len(ESTIMATE)-1)), result["unavailable"])
    d, a, b, gap = [result[k] for k in ESTIMATE[:4]]
    require(a-b == gap and min(a, b) >= 0, "different contrast")
    point = (d, a, b, gap, *(percent(x, d) for x in (a, b, gap)))
    signs = result.get("signs", (None,)*3)
    if "interval" in result:
        lo, hi = result["interval"]
        require(lo <= hi, "invalid interval")
        interval = lo, hi, percent(lo, d), percent(hi, d)
    else:
        interval = (None,)*4
    return (*point, *signs, *interval, None)


def label(value):
    if isinstance(value, (list, tuple)):
        return "(" + "|".join(map(str, value)) + ")"
    return value


def bands(data):
    for name in ROSTERS:
        for group in LABELS:
            yield name, group, data["panels"][name]["bands"][group]


def rates(data):
    yield "cohort", "band", "measure", "condition", "value", *ESTIMATE
    for name, group, info in bands(data):
        prefix = name, group, "all_six"
        yield *prefix, "all", None, *estimate(info["overall"])
        for order in ORDERS:
            yield name, group, "one_order", "priority", "P"+order, *estimate(info["orders"][order])
        for row in info["buckets"]:
            yield *prefix, "bucket", row["bucket"], *estimate(row["only"])
        for field, rows in sorted(info["conditions"].items()):
            for row in rows:
                yield *prefix, field, label(row["value"]), *estimate(row)
    main = data["primary"]
    for row in main["rows"]:
        item = dict(row, denominator=main["split_denominator"])
        yield "NH", "high", "all_six", "split", row["split"], *estimate(item)


def omissions(data):
    yield "cohort", "band", "omit", "value", "dyad", "removed_coordinates", *ESTIMATE
    for name, group, info in bands(data):
        for row in info["buckets"]:
            yield name, group, "bucket", row["bucket"], None, row["width"], *estimate(row["without"])
        if group != "high":
            continue
        for field, rows in sorted(info["omissions"].items()):
            for row in ([rows] if field == "other_map_cutoffs" else rows):
                value = label(row.get("value", row.get("split")))
                yield name, group, field, value, row.get("dyad"), row.get("removed"), *estimate(row)


def coordinates(data):
    columns = ["height", "velocity", "fuel", "bucket", "slack", "n", "live", "peer", "both", "both_zero"]
    yield "cohort", *columns, "live_only", "peer_only", "neither", "live_percent", "peer_percent", "delta_pp"
    for name in ROSTERS:
        points = data["panels"][name]["bands"]["high"]["coordinates"]
        require(points["columns"] == columns and len(points["rows"]) == 394, "missing high coordinates")
        for row in points["rows"]:
            n, a, b, both, zero = row[5:]
            neither = n-a-b+both
            require(n == 720 and 0 <= zero <= neither and 0 <= both <= min(a,b), "invalid paired coordinate")
            yield name, *row, a-both, b-both, neither, *(percent(x, n) for x in (a, b, a-b))


def losses(data):
    yield ("cohort", "band", "partition", "level", "positions", "unit", "mass_denominator",
           *(arm+"_"+k for arm in ARMS for k in FIELDS), "net_units", "contribution_pp")
    for name, group, info in bands(data):
        account = info["accounts"]
        d = account["mass_denominator"]
        require(set(account["by"]) == set(PARTITIONS), "different attribution keys")
        for field in PARTITIONS:
            cells = account["by"][field]
            require(sum(row["net_units"] for row in cells.values()) == account["unit"]*account["delta"],
                    "loss ledger does not balance")
            for key, row in sorted(cells.items()):
                value = "P"+key if field == "order" else key
                net = row["net_units"]
                yield (name, group, field, value, account["positions"], account["unit"], d,
                       *(row[arm][k] for arm in ARMS for k in FIELDS), net, percent(net, d))


def pairs(data):
    yield "cohort", "band", "partition", "level", "positions", "denominator", *COUNTS, "contribution_pp"
    for name, group, info in bands(data):
        account = info["accounts"]
        d = account["denominator"]
        for field in ("paired", "launch"):
            values = account[field]
            require(sum(row["weight"] for row in values.values()) == d, "different paired denominator")
            for key, row in sorted(values.items()):
                yield (name, group, field, key, account["positions"], d, *(row[k] for k in COUNTS),
                       percent(row["live_weight"]-row["peer_weight"], d))


def curves(data):
    cols = ("step", "all_six", "any_six", "first", "gain", "loss")
    yield "cohort", "arm", "denominator", *cols, *("P"+k for k in ORDERS)
    for name in ROSTERS:
        for side in ARMS:
            obj = data["panels"][name]["exploration"]["curves"][side]
            require([r["step"] for r in obj["frames"]] == list(range(0,40001,2000)), "changed frame sequence")
            for row in obj["frames"]:
                yield name, side, obj["denominator"], *(row[k] for k in cols), *row["orders"]


TABLES = dict(rates=rates, omissions=omissions, coordinates=coordinates, losses=losses, pairs=pairs, curves=curves)


def projections(data, guard):
    """Do not extrapolate missing strata or materialize raw students by launch."""
    result = {}
    for key, render in TABLES.items():
        guard()
        raw, count = csv_bytes(render(data), guard)
        require(len(raw) < 1_000_000, "oversized projection")
        result["altitude_"+key+".csv"] = (raw, count)
    return result
