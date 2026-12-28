"""CSV projections of the paired evidence. Preserve exact numerators and original addresses."""
import csv
from decimal import Decimal, localcontext
from io import StringIO

from ..orders.flight import ORDERS
from ..orders.paired import SCALE
from .cases import link
from .protocol import ARMS, FRAMES, SH, SIZES, require
from .receipt import SC_FIELDS
from .statistics import AREA_FACTOR, DEN, PAIRS, PEOPLE
from .subsets import names

PAIRED_FIELDS = ("a", "b", "a_only", "b_only", "both", "neither", "delta", "denominator")
RATE_COLUMNS = ("scope", "metric", "steps", "A", "B", *PAIRED_FIELDS, "delta_pp",
                "wins", "ties", "losses", "interval_low", "interval_high", "inference")
CONTRASTS = ("J", "S", "clock_J", "clock_S")


def pp(value, denominator):
    """Round percentage points for display. All arithmetic uses integer columns."""
    with localcontext() as ctx:
        ctx.prec = 36
        return format(Decimal(100*value)/denominator, ".12f")


def positions(limit):
    return [f"B{i+1}" for i in range(limit)]


def emit(title, rows, guard):
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    require(len(set(title)) == len(title), "duplicate column")
    writer.writerow(title)
    count = 0
    for row in rows:
        if count % 256 == 0:
            guard()
        require(len(row) == len(title), "incorrect width " + str(title))
        writer.writerow(row)
        count += 1
    require(count, "empty export")
    return buffer.getvalue().encode("utf-8")


def rate_rows(data, block, label):
    for t, row in enumerate([*block["curves"], block["areas"]]):
        for k in CONTRASTS:
            p = row[k]
            what = k[-1]
            interval, strength = ("", ""), "exploratory"
            steps = FRAMES[t] if t < len(FRAMES) else ""
            if label == "SH" and t == len(FRAMES)-1 and k == "J":
                interval, strength = data["primary"]["interval"], "primary"
            if t == len(FRAMES):
                what += "_area"
                if label == "SH" and k == "S":
                    interval = data["bootstrap"]["area_S"]
            yield [label, what, steps, "live", "clock" if k.startswith("clock") else "peer",
                   *(p[x] for x in PAIRED_FIELDS), pp(p["delta"], p["denominator"]),
                   *p["signs"], *interval, strength]


def rates(data, detail):
    yield from rate_rows(data, data, "SH")
    for block in detail["bucket_series"]:
        yield from rate_rows(data, block, "B"+str(block["bucket"]))


def split_rows(data, detail):
    omitted = detail["empirical"]["leave_one_split"]
    for j, name in enumerate(SH):
        drop = omitted[j]
        require(drop["split"] == name, "misaligned omissions")
        for t, values in enumerate(data["splits"][name]):
            j_value = values[0]-values[1]
            require(j_value == data["curves"][t]["J"]["split"][j], "misaligned splits")
            terminal = t == len(FRAMES)-1
            extra = [drop["units"], drop["denominator"], *drop["signs"]] if terminal else [""]*5
            yield [name, FRAMES[t], *values, DEN//len(SH), j_value, pp(j_value, DEN//len(SH)),
                   values[3]-values[4], *extra]


def margins(data):
    for t, row in enumerate(data["margins"]):
        joint = data["curves"][t]["J"]
        for j, order in enumerate(ORDERS):
            a, b, c = (v[j] for v in row["ordered"])
            base = data["old_endpoint"][j]
            original = [*base["signs"], *base["interval"]] if t == len(FRAMES)-1 else [""]*5
            yield [FRAMES[t], order, a, b, c, a-b, pp(a-b, DEN), DEN, *row["minima"],
                   row["minima_delta"], row["min_paired"], joint["a"], joint["b"], joint["delta"],
                   a-joint["a"], b-joint["b"], *original]


def students(people):
    for row in people:
        a, b, c = row["rates"]
        sample = [link(row["addresses"][k]) if k in row["addresses"] else "" for k in ("help", "harm")]
        yield [row["split"], row["seed"], row["slots"], a, b, c, SCALE, a-b, pp(a-b, SCALE),
               row["live_only"], row["peer_only"], row["area_S"], AREA_FACTOR*SCALE,
               *row["single"], *sample]


def interventions(detail):
    for steps, left, right, count, units in detail["paired_profiles"]:
        yield [steps, *(int(x) for x in left+right), count, units, DEN]


def onset(detail):
    for arm in ARMS["SH"]:
        for event, hist in sorted(detail["attainment"][arm].items()):
            for i, pair in enumerate(hist):
                yield [arm, event, FRAMES[i] if i != 21 else "", int(i == 21), *pair, DEN]


def changes(values):
    return " ".join(row[0] for row in values)


def coordinates(rows):
    for item in rows:
        for field, steps in (("early", 6000), ("final", 40000)):
            row = item[field]
            yield [*item["start"], steps, item["copies"], item["slots"],
                   " ".join(map(str, item["buckets"])), row["net"], *row["gap"], pp(*row["gap"]),
                   *row["signs"], changes(row["changed"])]


def subsets(detail):
    for row in detail["subsets"]["rows"]:
        extras = [v for pair in row["extra"] for v in pair]
        first = row["first_210"]
        yield ["SC" if "_" in row["arm"] else "SH", row["arm"], row["scope"], row["metric"],
               row["steps"], row["slots"], row["denominator"], *row["joint"], *extras,
               min(m.bit_count() for m in row["smallest"]),
               " | ".join(" ".join(names(mask)) for mask in row["smallest"]),
               link(first) if first else ""]


def cases(detail):
    for label, item in sorted(detail["examples"].items()):
        chk = detail["case_checks"][label]
        yield [label, item["split"], item["seed"], item["b"], item["i"], *item["start"],
               item["arm"], item["scope"], item["order"], chk["steps"],
               chk["first_between"], chk["first_order"], chk["first_selected"],
               *("" if chk[k] is None else FRAMES[chk[k]] for k in ("last_loss", "durable")),
               chk["link"], chk["sha256"]]


def tables(timer, publication, people, coords, samples):
    data, detail = publication["summary"], publication["diagnostics"]
    outputs = {}

    def save(name, title, rows):
        with timer.batch():
            path = "retention_" + name + ".csv"
            require(path not in outputs, "duplicate export")
            outputs[path] = emit(title, rows, timer.check)

    save("curves", RATE_COLUMNS, rates(data, detail))
    save("splits", ["split", "steps", *data["split_fields"], "denominator", "J_delta", "J_delta_pp",
                    "S_delta", "omit_delta", "omit_denominator", "omit_wins", "omit_ties", "omit_losses"],
         split_rows(data, detail))
    save("margins", ["steps", "order", "live", "peer", "clock", "gap", "gap_pp", "denominator",
                     "min_live", "min_peer", "min_clock", "difference_of_minima", "minimum_difference",
                     "J_live", "J_peer", "J_delta", "extra_live", "extra_peer", "wins", "ties",
                     "losses", "simultaneous_low_031", "simultaneous_high_031"], margins(data))
    save("students", ["split", "seed", "slots", "live", "peer", "clock", "denominator",
                      "delta", "delta_pp", "live_only_n", "peer_only_n", "S_area_delta",
                      "S_area_denominator", *("delta_"+o for o in ORDERS), "live_only", "peer_only"],
         students(people))
    save("events", ["arm", "event", "slots", "units", "denominator", *positions(len(SIZES))],
         ([a, k, r["total"], r["units"], DEN, *r["by_bucket"]]
          for a in ARMS["SH"] for k, r in sorted(data["events"][a].items())))
    save("attainment", ["arm", "event", "steps", "no_event", "slots", "units", "denominator"],
         onset(detail))
    save("onsets", ["event", "live_steps", "peer_steps", "slots", "units", "denominator"],
         ([kind, FRAMES[i] if i < 21 else "", FRAMES[j] if j < 21 else "", count, mass, DEN]
          for kind, i, j, count, mass in detail["paired_onset"]))
    save("mechanisms", ["steps", *(a+"_"+s for a in ("live", "peer")
                                  for s in ("012", "empty", "tie", "both")),
                        "slots", "units", "denominator"], interventions(detail))
    save("transitions", ["live_6000", "peer_6000", "live_40000", "peer_40000", "slots", "units",
                         "denominator"], ([*row, DEN] for row in detail["early_followup"]))
    save("omissions", ["height", "velocity", "fuel", "steps", "copies", "slots", "buckets",
                       "removed_net_slots", "remaining_delta", "denominator", "gap_pp",
                       "wins", "ties", "losses", "changed_splits"], coordinates(coords))
    save("sparse", ["draw0", "width", "delta", "denominator", "gap_pp", "wins", "ties", "losses"],
         ([r["draw"], r["width"], r["delta"], r["denominator"],
           pp(r["delta"], r["denominator"]), *r["signs"]] for r in samples))
    save("subsets", ["panel", "arm", "scope", "metric", "steps", "slots", "denominator",
                     "joint_n", "joint_units", *("extra_"+o+s for o in ORDERS for s in ("_n", "_units")),
                     "size", "smallest_order_sets", "first_210_exception"], subsets(detail))
    save("cases", ["example", "split", "seed", "bucket", "index0", "height", "velocity", "fuel",
                   "focus", "scope", "order", "steps", "between_tick", "orders_tick",
                   "vs_012_tick", "last_loss_steps", "durable_steps", "link", "replay_sha256"],
         cases(detail))
    save("sc", ["steps", *SC_FIELDS, "denominator"],
         ([row["steps"], *(row[k] for k in SC_FIELDS), data["sc"]["denominator"]]
          for row in data["sc"]["curves"]))
    return outputs
