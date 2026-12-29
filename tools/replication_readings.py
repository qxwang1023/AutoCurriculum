"""Check identical English and Chinese numerical rows against the sealed studies.

The primary comparison, the two losing splits and tie, and fixed-course
bucket totals can be read without a built 033 report. The split-level
fixed comparison and other tables require the complete published analysis.
Use --show to print the rows for review. No file is written.
"""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import permutations
import json
from math import comb
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.replication.evidence import INDEX, RESULT, TOTAL, Store
from autocurriculum.replication.enrollment import materialize
from autocurriculum.replication.protocol import Budget, Study
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools import replication_concentration as concentration
from tools import replication_endpoint as ep
from tools.replication_endpoint import ensure, signs


def number(n, d, *, signed=False):
    """Percentage points. Keep integer ties exact through decimal rounding."""
    ensure(type(n) is type(d) is int and d > 0, "invalid table quantity")
    with localcontext() as ctx:
        ctx.prec = 50
        value = Decimal(n)*100/d
        return format(value, "+.6f" if signed and n else ".6f") + ("" if signed else "%")


def diff(n, d):
    return number(n, d, signed=True)


def tally(values):
    return " / ".join(map(str, values))


def line(*parts):
    return "| " + " | ".join(map(str, parts)) + " |"


def compared(label, a, b, d, votes, bounds=None):
    parts = [label, number(a, d), number(b, d), diff(a-b, d)]
    if bounds is not None:
        parts.append("[" + ", ".join(diff(t, d) for t in bounds) + "]")
    return line(*parts, tally(votes))


def rate_row(label, value, bounds=None):
    ensure(value["delta"] == value["a"]-value["b"], "wrong contrast")
    return compared(label, value["a"], value["b"], value["denominator"], value["signs"], bounds)


CHECKS = ("draw_tv", "draw_gap", "step_tv", "step_gap", "overlap", "task_tv")


def exposure_table(gates, pooled):
    """Distinguish a pooled statistic from the most adverse individual split."""
    ensure(len(gates) == len(ep.NH) and ep.match(pooled) and all(map(ep.match, gates)),
           "missing or failed practice check")
    limits = ("≤ 0.030", "≤ 0.015", "≤ 0.030", "≤ 0.015", "≥ 0.970", "≤ 0.030")
    rows = []
    for name, column, value, limit in zip(CHECKS, zip(*gates, strict=True), pooled, limits, strict=True):
        worst = (min if name == "overlap" else max)(column)
        rows.append(line(name, limit, f"{value:.8f}", f"{worst:.8f}", ep.NH[column.index(worst)]))
    return rows


def fixed_coverage(practice):
    """Only the four bucket distribution limits apply to the fixed course."""
    def checked(row, flag):
        ensure(len(row) == 4 and all(type(v) is float and 0 <= v <= 1 for v in row),
               "invalid fixed-course gate")
        passed = all(x <= bound for x, bound in zip(row, limits, strict=True))
        ensure(passed is flag, "fixed-course matching decision")
        return passed

    limits = (0.03, 0.015)*2
    pool = practice["pooled"]
    pooled = [pool[k][m] for k in ("draw", "step") for m in ("mean_tv", "max_gap")]
    checked(pooled, pool["adequate"])
    splits = practice["by_split"]
    ensure([s["split"] for s in splits] == list(ep.NH), "fixed-course split order")
    count = sum(checked(s["values"], s["matched"]) for s in splits)
    ensure(count == practice["matched_splits"], "number of fixed-course matches")
    rows = []
    for j, (key, limit) in enumerate(zip(CHECKS[:4], limits, strict=True)):
        values = [s["values"][j] for s in splits]
        high = max(values)
        rows.append(line(key, f"≤ {limit:.3f}", f"{pooled[j]:.8f}", f"{high:.8f}",
                         ep.NH[values.index(high)], sum(v > limit for v in values)))
    return rows


def fixed_counts(live, totals, counts):
    """Five fixed-course totals identify the mean but cannot identify split wins."""
    rows, a, b = [], 0, 0
    for j, (n, (left, _), right) in enumerate(zip(ep.WIDTHS, totals, counts, strict=True), 1):
        size = n*720
        ensure(type(left) is type(right) is int and 0 <= min(left, right) <= max(left, right) <= size
               and ep.FULL % (5*size) == 0, "invalid fixed-course bucket")
        weight = ep.FULL//(5*size)
        a += weight*left
        b += weight*right
        rows.append(line(f"B{j}", f"{left:,}", f"{right:,}", f"{size:,}",
                         diff(left-right, size), diff(left-right, 5*size)))
    ensure(a == live, "live counts changed between controls")
    return rows, b


def fixed_reading(timer, raw, totals, data=None):
    """Read the fixed-course seal after the primary reader has checked its own chain."""
    store = Store(Study.open(timer))
    ensure(RESULT in store.data and store.tags[INDEX].hex() == raw[-1]["index.bin"],
           "missing fixed-course observations or changed primary index")
    live = raw[0]["live"]
    counts = TOTAL.unpack(store.data[RESULT][32:])
    rows, fixed = fixed_counts(live, totals, counts)
    gate = store.gate(clock=True).values()
    if data is not None:
        control = data["clock"]
        pool = control["practice"]["pooled"]
        expected = tuple(pool[k][m] for k in ("draw", "step") for m in ("mean_tv", "max_gap"))
        analysis = control["analysis"]
        end = analysis["curves"][-1]["J"]
        ensure(store.study.identity.hex() == data["program"] and store.tags[RESULT].hex() == control["index"]
               and gate == expected and counts == tuple(b["final"]["b"] for b in analysis["buckets"])
               and (end["a"], end["b"], end["denominator"]) == (live, fixed, ep.FULL),
               "fixed comparison differs from the sealed counts")
    store.unchanged()
    return rows, fixed, gate


def raw_tables(old, new, blocks):
    output = []
    for title, result in (("032 · SH", old), ("033 · NH", new)):
        ensure(result["delta"] == result["live"]-result["peer"] and result["denominator"] == ep.FULL
               and result["signs"] == signs(result["split"]), "wrong paired endpoint")
        output.append(compared(title, result["live"], result["peer"], ep.FULL,
                               result["signs"], result["interval"]))
    exceptions = []
    totals = [[0, 0] for _ in ep.WIDTHS]
    retained = [[] for _ in ep.WIDTHS]
    for name, data, delta in zip(ep.NH, blocks, new["split"], strict=True):
        a, b, gap, students = ep.fractions(data)
        ensure(gap*ep.UNIT == delta, name+" gap")
        counts = []
        for j, width in enumerate(ep.WIDTHS):
            live = sum(data[2*j::10])
            peer = sum(data[2*j+1::10])
            totals[j][0] += live
            totals[j][1] += peer
            counts.append(live-peer)
            retained[j].append((gap-Fraction(live-peer, 100*width))*5/4)
        ensure(gap == sum(Fraction(c, 100*n) for c, n in zip(counts, ep.WIDTHS, strict=True)),
               name+" lost bucket weight")
        if gap <= 0:
            exceptions.append(line(name, tally(counts), number(a.numerator, a.denominator),
                                   number(b.numerator, b.denominator), diff(delta, ep.UNIT), tally(students)))
    groups = []
    for i, (width, (a, b)) in enumerate(zip(ep.WIDTHS, totals, strict=True), 1):
        size = width*720
        groups.append(line("B"+str(i), width, f"{a:,}", f"{b:,}", f"{size:,}", diff(a-b, size),
                           diff(a-b, 5*size)))
    ensure(sum(Fraction(a-b, 3600*n) for n, (a, b) in zip(ep.WIDTHS, totals, strict=True))
           == Fraction(new["delta"], ep.FULL), "pooled weighting")
    residuals = []
    for i, differences in enumerate(retained, 1):
        mean = sum(differences)/len(differences)
        residuals.append(line(f"B{i}", diff(mean.numerator, mean.denominator), tally(signs(differences))))
    return dict(primary=output, exceptions=exceptions, buckets=groups, residuals=residuals), totals


def endpoints(timer):
    old = ep.historical(ROOT, timer)
    with timer.batch():
        program = ep.identify(ROOT, timer)
        blocks, words, gates, pooled, tags = ep.receipts(ROOT, program, timer.check)
        new = ep.analysis(blocks, ep.match(pooled), timer.check)
        rows, totals = raw_tables(old, new, blocks)
        rows["practice"] = exposure_table(gates, pooled)
        ensure(old["decision"] == new["decision"] == "gain", "published interpretation no longer valid")
        return rows, (new, gates, words, pooled, tags), totals


def discordance(panel, counts, endpoint):
    """Raw slot frequencies and their bucket-weighted contributions have different units."""
    cells = ("both", "a_only", "b_only", "neither")
    for row, denominator in ((counts, 255600), (endpoint, ep.FULL)):
        ensure(sum(row[k] for k in cells) == row["denominator"] == denominator
               and row["a_only"]-row["b_only"] == row["delta"] == row["a"]-row["b"]
               and row["both"]+row["a_only"] == row["a"]
               and all(type(row[k]) is int and row[k] >= 0 for k in cells), "invalid paired slots")
    return line(panel, *(format(counts[k], ",") for k in cells),
                diff(endpoint["a_only"], ep.FULL), diff(-endpoint["b_only"], ep.FULL))


def failure_table(classes, successes, checkpoint):
    """Partition misses on each side, including slots that both arms missed."""
    failures = ("mixed", "divergent_miss", "unique_miss", "forced_miss")
    passing = ("divergent_land", "unique_land", "forced_land")
    ensure(checkpoint["step"] == 40000 and set(classes) == {"live", "peer"}, "unexpected flight panel")
    rows = []
    for j, arm in enumerate(("live", "peer")):
        values = classes[arm]["final"]
        # A sparse Counter serializes only observed classes. Recover a zero only
        # if the full denominator, success count and mixed count all agree.
        ensure(set(values) <= set(failures+passing) and all(type(v) is int and v > 0 for v in values.values())
               and sum(values.values()) == 255600, "incomplete trajectory classes")
        passed = sum(values.get(k, 0) for k in passing)
        parts = [values.get(k, 0) for k in failures]
        summary = checkpoint["measures"]
        ensure(passed == successes[j] == summary["six"]["raw"][j] and
               parts[0]+passed == summary["some"]["raw"][j], "different fixed-order outcomes")
        rows.append(line(arm, *(f"{v:,}" for v in parts), f"{sum(parts):,}"))
    return rows


def mass_table(influence, endpoint):
    """One separate partition per unit of interest. Do not add masses across rows."""
    sizes = dict(split=36, dyad=360, student=720, bucket=5, coordinate=1780)
    rows = []
    for key, n in sizes.items():
        aggregate = influence["concentration"][key]
        pos, neg = aggregate["positive"], aggregate["negative"]
        signs = aggregate["signs"]
        ensure(sum(signs) == n and signs[0] == pos["units"] and signs[2] == neg["units"]
               and pos["mass"]-neg["mass"] == aggregate["total"] == endpoint, "concentration mismatch")
        for side in (pos, neg):
            ensure(0 <= side["half"] <= side["units"] and
                   sum(v for _, v in side["leaders"]) == side["top_five"] <= side["mass"],
                   "concentration leaders")
        rows.append(line(key, tally(signs), diff(pos["mass"], ep.FULL), diff(-neg["mass"], ep.FULL),
                         pos["half"], neg["half"]))
    return rows


def leaders_table(influence):
    rows = []
    for key in ("split", "dyad", "student", "bucket", "coordinate"):
        for label, sign in (("positive", 1), ("negative", -1)):
            side = influence["concentration"][key][label]
            fields = []
            for address, amount in side["leaders"]:
                if key == "dyad":
                    address = f"{address[0]}/{address[1]}"
                elif key == "bucket":
                    address = f"B{address}"
                elif key == "coordinate":
                    address = str(tuple(address))
                fields.append(f"{address} ({diff(sign*amount, ep.FULL)})")
            ensure(len(fields) == min(5, side["units"]), "incomplete top five")
            rows.append(line(key+" "+("+" if sign > 0 else "−"),
                             diff(sign*side["top_five"], ep.FULL), " · ".join(fields) or "—"))
    return rows


def learning_table(students):
    """An onset is known only after observing its third checkpoint."""
    series = []
    for arm in ("live", "peer"):
        observed = students[arm]
        data = observed["first_three"]
        ensure(len(data) == 20 and all(type(n) is int and n >= 0 for n in data)
               and sum(data) == 720 and data[-1] == observed["nonattainers"], "onset histogram")
        series.append(data)
    onset = [line(f"{2000*t:,}", f"{2000*(t+2):,}", left, right)
             for t, (left, right) in enumerate(zip(*series, strict=True)) if t < 19 and left+right]
    onset.append(line("—", "—", series[0][-1], series[1][-1]))
    peaks = []
    for key in ("B5", "worst", "decline"):
        pair = students[key]
        ensure(pair["denominator"] == ep.FULL and sum(pair["signs"]) == 720
               and all(0 <= pair[k] <= ep.FULL for k in ("a", "b")), "invalid student summary")
        peaks.append(rate_row(key, pair))
    ensure(all(students["worst"][side] <= students["B5"][side] for side in ("a","b")),
           "worst bucket exceeds B5")
    return dict(onsets=onset, peaks=peaks)


def cluster_table(grouped, pairs, prior):
    """Fewest wins and smallest mean need not come from the same deletion."""
    rows = []
    for name in ("height", "speed", "height_speed"):
        group = grouped[name]
        keys = [tuple(r["key"]) for r in group]
        valid = [r for r in group if r["available"]]
        ensure(keys == sorted(set(keys)) and sum(r["coordinates"] for r in group) == 1780
               and all(r.get("empty") and "value" not in r for r in group if not r["available"]),
               "incomplete omission groups")
        if not valid:
            rows.append(line(name, len(group), len(group), "—", "—", "—"))
            continue
        ensure(all(sum(r["signs"]) == 36 and min(r["signs"]) >= 0 for r in valid)
               and (len(group) != len(valid) or sum(r["occurrences"] for r in valid) == 12780),
               "invalid group coverage")
        worst = min(valid, key=lambda r: Fraction(*r["value"]))
        wins = [r["signs"][0] for r in valid]
        rows.append(line(name, len(group), len(group)-len(valid), diff(*worst["value"]),
                         min(wins), sum(w < 27 for w in wins)))
    histogram = pairs["histogram"]
    smallest, narrowest = (pairs["examples"][k] for k in ("least", "fewest_wins"))
    votes = [tuple(row[:3]) for row in histogram]
    width = min(w for w, *_ in histogram)
    ensure(all(w+t+l == 36 and min(w,t,l) >= 0 and n > 0 for w,t,l,n in histogram)
           and votes == sorted(set(votes)) and all(tuple(r["signs"]) in votes for r in (smallest, narrowest))
           and pairs["coordinates"] == 1780 and sum(r[3] for r in histogram) == pairs["n"] == comb(1780,2)
           and pairs["below_27"] == sum(n for w,_,_,n in histogram if w < 27)
           and width == narrowest["signs"][0] and 0 <= pairs["nonpositive"] <= pairs["n"]
           and Fraction(*smallest["value"]) <= Fraction(*narrowest["value"])
           and (smallest["value"][0] <= 0) == bool(pairs["nonpositive"]), "inconsistent pair omissions")
    rows.append(line("two", f'{pairs["n"]:,}', 0, diff(*smallest["value"]), width, f'{pairs["below_27"]:,}'))
    ensure(prior["occurrences"] == 21 and sum(prior["signs"]) == 36, "incomplete prior omissions")
    wins = prior["signs"][0]
    rows.append(line("prior", 1, 0, diff(*prior["value"]), wins, int(wins < 27)))
    return rows


def geography_tables(geo, old, new):
    """Track old coordinate signs and the two sources of change on common starts."""
    def ratio(key):
        n, d = geo[key]
        ensure(type(n) is type(d) is int and d > 0, "invalid geographic fraction")
        return Fraction(n, d)

    denominator = ep.FULL
    ensure(geo["denominator"] == denominator and geo["common"] == 1780 and
           not geo["only_NH"] and len({tuple(q) for q in geo["only_SH"]}) == len(geo["only_SH"]) == 2,
           "unexpected support for the paired panels")
    axes = ("frequency", "conditional", "unshared")
    change = ratio("difference")
    ensure(ratio("NH") == Fraction(new, denominator) and ratio("SH") == Fraction(old, denominator)
           and change == ratio("NH")-ratio("SH") == sum(map(ratio, axes)), "different gap decomposition")
    factors = [line("NH − SH", *(diff(*geo[k]) for k in (*axes, "difference")))]
    report = geo["by_old_sign"]
    ensure([r["label"] for r in report] == ["positive", "negative", "zero", "unseen"],
           "missing prior sign class")
    for panel, n, delta in (("SH", 1782, old), ("NH", 1780, new)):
        for column, size in (("copies", 12780), ("coordinates", n), ("units", delta), ("weight", denominator)):
            values = [r[panel+"_"+column] for r in report]
            ensure(sum(values) == size and all(type(v) is int and (column == "units" or v >= 0)
                                               for v in values), "different historical sign totals")
    rows = []
    for row, expected in zip(report, (1, -1, 0, 0), strict=True):
        a, b = row["SH_coordinates"], row["NH_coordinates"]
        votes = [row["NH_"+k] for k in ("positive", "zero", "negative")]
        x, y = row["SH_units"], row["NH_units"]
        ensure(all(type(i) is int and i >= 0 for i in votes) and sum(votes) == b <= a and
               (x > 0)-(x < 0) == expected and abs(x) <= row["SH_weight"] and abs(y) <= row["NH_weight"]
               and (votes[0] or y <= 0) and (votes[2] or y >= 0), "inconsistent historical sign row")
        if row["label"] == "unseen":
            ensure(not a and not any(v for k, v in row.items() if k != "label"), "unexpected NH-only mass")
            continue
        rows.append(line(row["label"], f"{a:,}", f"{b:,}", tally(votes),
                         diff(x, denominator), diff(y, denominator)))
    return dict(factors=factors, historical_signs=rows)


def support_table(panel, checkpoints, curves):
    """Compare fixed priorities with the full set of greedy paths in one panel."""
    support = []
    for step, item in zip((6000, 40000), checkpoints, strict=True):
        frame = curves[step//2000]
        ensure(item["step"] == frame["steps"] == step, "wrong decision checkpoint")
        six = item["measures"]["six"]
        ensure(all(six[k] == frame["J"][k] for k in ("a", "b", "delta", "split"))
               and len(six["split"]) == 36 and sum(six["split"]) == six["delta"] == six["a"]-six["b"],
               "different six-order comparison "+panel)
        for k, arm in enumerate(("live", "peer")):
            r = {name: value["raw"][k] for name, value in item["measures"].items()}
            w = {name: value[("a","b")[k]] for name, value in item["measures"].items()}
            for figures, limit in ((r, 255600), (w, ep.FULL)):
                ensure(all(type(n) is int for n in figures.values())
                       and 0 <= figures["sure"] <= figures["six"] <= figures["210"] <= figures["some"]
                       <= figures["possible"] <= limit
                       and figures["six"]-figures["sure"] == figures["adaptive_loss"]
                       and figures["possible"]-figures["some"] == figures["adaptive_rescue"]
                       and figures["210"]-figures["six"] == figures["missed_by_210"], "bad order support")
            support.append(line(f"{panel} · {arm} · {step:,}", *(format(r[j], ",") for j in
                                ("six", "missed_by_210", "adaptive_loss", "adaptive_rescue"))))
    return support


def changing_priority(start, path):
    """Check a published path and find its first prefix impossible for any fixed priority.

    The path supplies the masks. Full policy and off-path checks live in the
    flight and branching replays. This smaller check requires no retraining.
    """
    def triple(x):
        return type(x) is list and len(x) == 3 and all(type(v) is int for v in x)

    ensure(triple(start) and 1 <= start[0] <= 40 and start[2] >= 0, "invalid launch")
    ensure(type(path) is list and 1 <= len(path) <= 24, "invalid path length")
    possible = list(permutations((0, 1, 2)))
    first = None
    state = start
    for tick, row in enumerate(path, 1):
        h, v, fuel = state
        moves = range(min(fuel, 2)+1)
        mask, thrust = row["mask"], row["action"]
        ensure(triple(row["state"]) and row["state"] == state, "discontinuous path")
        ensure(type(mask) is int and 0 <= mask < 1 << len(moves), "impossible mask")
        eligible = {a for a in moves if mask == 0 or (1 << a) & mask}
        ensure(type(thrust) is int and thrust in eligible, "ineligible thrust")
        possible = [order for order in possible if next(a for a in order if a in eligible) == thrust]
        if not possible and first is None:
            first = tick
        velocity = v + thrust - 1
        level = h + velocity
        state = [max(0, level), velocity, fuel-thrust]
        end = ""
        if level <= 0:
            end = "soft" if velocity >= -1 else "crash"
        elif level > 40:
            end = "escape"
        elif tick == 24:
            end = "timeout"
        ensure(triple(row["after"]) and row["after"] == state, "different path state")
        ensure(row["end"] == end and bool(end) == (tick == len(path)), "wrong termination")
    ensure(first is not None, "a fixed priority can take the entire path")
    return first, end


def witness_table(witnesses, panel):
    """Bind both selected 6,000-step examples to their registered launch and student."""
    kinds = {"loss_6000": 6, "rescue_6000": 0}
    ensure(witnesses.keys() == kinds.keys(), "missing or unexpected priority example")
    rows = []
    for name, passes in kinds.items():
        item = witnesses[name]
        split, student, arm = item["split"], item["seed"], item["arm"]
        ensure(split in panel and type(student) is int and student in panel[split]["seeds"]
               and arm in ("live", "peer") and type(item["step"]) is int and item["step"] == 6000,
               "wrong priority example identity")
        groups = materialize(panel[split], "sealed")
        bucket, index = item["bucket"], item["index"]
        ensure(type(bucket) is type(index) is int and 1 <= bucket <= len(groups)
               and 0 <= index < len(groups[bucket-1])
               and item["start"] == list(groups[bucket-1][index]), "wrong priority example launch")
        path = item["path"]
        tick, end = changing_priority(item["start"], path)
        ensure(type(item["fixed_passes"]) is int and item["fixed_passes"] == passes
               and (end == "soft") == (passes == 0), "wrong side of the six-order comparison")
        masks, actions = ("".join(str(row[key]) for row in path) for key in ("mask", "action"))
        rows.append(line(f"{split} · {arm}", student, tuple(item["start"]), f"{passes}/6",
                         f"`{masks}`", f"`{actions}`", tick, end))
    return rows


def scope_table(old, study):
    changes = []
    for label, series in (("SH", old["mechanisms"]), ("NH", study["margins"])):
        for step, record in zip((6000, 40000), series, strict=True):
            values = [record[k] for k in ("original", "empty", "tie", "interaction", "joint")]
            ensure(sum(values[:4]) == values[-1] and record["steps"] == step
                   and record["denominator"] == ep.FULL, "bad scope contrast")
            changes.append(line(f"{label} · {step:,}", *(diff(v, ep.FULL) for v in values)))
    return changes


def orders_table(old, study, checkpoints):
    archive = json.loads((ROOT / "docs/replication-branches-sh.json").read_bytes())
    ensure(archive["panel"] == "SH" and archive["calibration"] and archive["enrollment"] == 0
           and archive["flights"] == 257644800, "incomplete SH branch audit")
    support = support_table("SH", archive["choices"]["checkpoints"], old["curves"])
    support.extend(support_table("NH", checkpoints, study["curves"]))
    return dict(scopes=scope_table(old, study), support=support)


def percentile_row(label, law, draws, scale):
    """The bounds on a population quantile must round outward, even for negative gaps."""
    total = 36**36
    slack = law["error"]
    ensure(law["denominator"] == scale and law["total"] == str(total)
           and type(slack) is int and slack >= 0 and law["exact"] is (slack == 0)
           and len(draws) == len(law["quantiles"]) == 2 and draws[0] <= draws[1],
           "invalid resampling scale")
    lows, cells = [], []
    for p, sampled, q in zip((1, 39), draws, law["quantiles"], strict=True):
        a, b = q["low"], q["high"]
        before, through = int(q["before"]), int(q["through"])
        ensure((q["numerator"], q["denominator"]) == (p, 40) and
               0 <= before*40 < p*total <= through*40 <= 40*total and
               type(a) is type(b) is int and b-a == slack and -scale <= a <= scale and
               q["sampled"] == sampled and q["difference"] == [sampled-b, sampled-a],
               "quantile mismatch")
        lows.append(a)
        if slack:
            unit = 100_000_000
            lower, upper = a*unit//scale, -(-b*unit//scale)
            cells.append(f"[{diff(lower, unit)}, {diff(upper, unit)}]")
        else:
            cells.append(diff(a, scale))
    ensure(lows[0] <= lows[1], "reversed quantiles")
    return line(label, "["+", ".join(diff(v, scale) for v in draws)+"]", *cells)


def resampling_tables(data):
    """Use the original signed SH report for its full distribution and compare both panels."""
    key = "report/retention.json"
    old = json.loads(ep.verified(ROOT, key, ep.baseline_inventory(ROOT)["outputs"][key]))
    hist, study = data["historical"], data["analysis"]
    ensure(all(hist[k] == old["summary"][k] for k in ("primary", "areas", "bootstrap")),
           "historical resampling inputs")
    earlier, current = old["diagnostics"]["empirical"], data["empirical"]
    rows, votes = [], []
    for name, point, law, j, s, mass in (
        ("SH", hist["primary"], earlier["laws"]["J"], hist["primary"]["interval"],
         (earlier["laws"]["area_S"], hist["bootstrap"]["area_S"]), earlier["win_mass"]),
        ("NH", data["primary"], current["J"], data["primary"]["bootstrap"]["interval"],
         (current["S"], study["bootstrap_S"]["interval"]), current["win_mass"]),
    ):
        rows.append(percentile_row(name+" · J", law, j, ep.FULL))
        rows.append(percentile_row(name+" · S", *s, 40*ep.FULL))
        wins = point["signs"][0]
        ensure(0 <= wins <= 36 and sum(point["signs"]) == 36, "wrong sign panel")
        count = sum(comb(36, n)*wins**n*(36-wins)**(36-n) for n in range(27, 37))
        ensure(mass == [str(count), str(36**36)], "wrong win threshold mass")
        votes.append(line(name, f"{wins} / 36", number(count, 36**36)))
    return dict(percentiles=rows, vote_mass=votes)


def follow_up(data, totals):
    old = data["historical"]
    study = data["analysis"]
    main = study["curves"][-1]["J"]
    for b, (a, c), removed in zip(study["buckets"], totals, data["grouped"]["bucket"], strict=True):
        ensure((b["final"]["a"], b["final"]["b"]) == (a, c), "different bucket summary")
        multiplier = ep.UNIT//(100*b["width"])
        kept = [all_five-multiplier*one for all_five, one in
                zip(main["split"], b["final"]["split"], strict=True)]
        ensure(removed["key"] == [b["bucket"]] and removed["width"] == b["width"]
               and removed["signs"] == signs(kept)
               and Fraction(*removed["value"]) == Fraction(sum(kept)*5, 4*ep.FULL),
               "wrong four-bucket residual")
    slots = [discordance("SH", old["unweighted_counts"]["J"], old["primary"]),
             discordance("NH", study["unweighted_counts"], study["curves"][-1]["J"])]
    mass = mass_table(data["concentration"]["final"], study["curves"][-1]["J"]["delta"])
    course = []
    for label, series in (("SH", old), ("NH", study)):
        for t in (3, 20):
            frame = series["curves"][t]
            course.append(rate_row(label+" · "+format(2000*t, ","), frame["J"]))
        for measure in ("J", "S"):
            course.append(rate_row(label+" · "+measure, series["areas"][measure]))
    events = []
    for label, series in (("SH", old), ("NH", study)):
        for arm in ("live", "peer"):
            stats = series["events"][arm]
            events.append(line(label+" · "+arm,
                               *(f'{stats[k]["total"]:,}' for k in ("ever", "lost", "recovered",
                                 "lost_again", "never", "unattained"))))
    left, right = [v["scopes"]["both"] for v in study["margins"]]
    orders = []
    for i, (a, b) in enumerate(zip(left["orders"], right["orders"], strict=True)):
        ensure(a["order"] == b["order"] == old["orders"][i], "mismatched priorities")
        sides = []
        for prior, now, current in zip(old["margins"], (a, b), (left, right), strict=True):
            past = prior["deltas"][i]
            ensure(past == prior["ordered"][0][i]-prior["ordered"][1][i], "invalid SH rate")
            old_rank = 1+sum(v > past for v in prior["deltas"])
            sides.extend((f"{diff(past, ep.FULL)} · {old_rank}",
                          f'{diff(now["delta"], now["denominator"])} · {current["rank"][i]}'))
        orders.append(line(a["order"], *sides))
    prior = []
    for q in sorted(data["prior"], key=lambda v: v["start"]):
        prior.append(line(str(tuple(q["start"])), len(q["splits"]), q["live_only"], q["peer_only"],
                          diff(*q["final"]["value"]), tally(q["final"]["signs"])))
    clock = data["clock"]
    ensure(clock is not None, "missing exploratory comparison")
    exploratory = [rate_row("NH · clock", clock["analysis"]["curves"][-1]["J"],
                            clock["bootstrap_J"]["interval"])]
    geography = geography_tables(data["geography"], old["primary"]["delta"], study["curves"][-1]["J"]["delta"])
    failure_kinds = failure_table(data["independent"]["classifications"], list(map(sum, zip(*totals, strict=True))),
                                 data["choices"]["checkpoints"][-1])
    return dict(course=course, events=events, orders=orders, prior=prior, exploratory=exploratory,
                leaders=leaders_table(data["concentration"]["final"]),
                clock_coverage=fixed_coverage(clock["practice"]),
                clusters=cluster_table(data["grouped"], data["coordinate_pairs"],
                                       data["concentration"]["final"]["prior_together"]),
                **learning_table(study["students"]),
                slots=slots, mass=mass, failure_kinds=failure_kinds, **geography,
                **orders_table(old, study, data["choices"]["checkpoints"]))


def recovery_record(row, primary):
    """A stopped timing run has no measured overall maximum. Keep this fact visible."""
    audit = row["recovery"]
    ensure(row["phase"] == "primary-paths" and row["maximum_batch_s"] is None and row["batches"] is None
           and audit["exit_code"] == 75 and audit["reason"] == "batch time limit reached"
           and audit["complete_ranges"] == [[1, 27], [28, 36]] and audit["restart"] == "NH28"
           and audit["abandoned_replay_steps"] == [0, 1_600_000]
           and audit["complete_digest"] == primary["digest"], "wrong path recovery boundary")
    left, right = audit["first_process_file_wall_s"], audit["continuation_wall_s"]
    ensure(0 < audit["first_complete_split_seconds"] < left and
           0 < audit["continuation_maximum_batch_s"] < min(right, 145)
           and audit["continuation_batches"] > 0 and abs(row["wall_s"]-left-right) < 0.000002,
           "wrong path recovery timing")
    return "—"


def expenses(record, primary, fixed):
    """Check the accounting identity. Local timings cannot be reproduced as constants."""
    arm, split = 36*20*40000, 2*20*40000
    one = 36*20*355*21*16
    phases = (("training", 2*arm, 0), ("uninterrupted-NH01", 0, split),
              ("verified", 0, 2*arm), ("index", 0, 2*arm), ("primary-paths", 0, 2*arm),
              ("clock", arm, 0), ("clock-verified", 0, 3*arm), ("clock-index", 0, arm),
              ("clock-paths", 0, arm))
    rows = []
    for (label, paid, replay), value in zip(phases, record["phases"], strict=True):
        ensure((value["phase"], value["independent"], value["regeneration"]) == (label, paid, replay),
               "charged interactions "+label)
        if label.endswith("-paths"):
            path = fixed if label == "clock-paths" else primary
            ensure(value["path_index"] == path["path_index"]
                   and value["ordered_flights"] == path["totals"]["flights"] == one*(replay//arm)
                   and value["flight_steps"] == path["totals"]["steps"], "unverified coverage")
        elif label == "uninterrupted-NH01":
            ensure(value["identical_bytes"] == 113, "NH01 recovery comparison")
        else:
            costs = value["arms"]
            expected = {"clock"} if label.startswith("clock") else set()
            if paid+replay >= 2*arm:
                expected.update(("live", "peer"))
            ensure(set(costs) == expected and sum(
                t["through_transcript_s"] for t in costs.values()) <= value["wall_s"],
                "incorrect arm billing")
            for item in costs.values():
                t, through = item["training_s"], item["through_transcript_s"]
                ensure(item["steps"] == arm and 0 < item["teacher_s"] <= t <= through
                       and 0 <= item["transcript_s"] and abs(through-t-item["transcript_s"]) < 0.000002,
                       "nested time fields")
        wall, longest, peak = (value[k] for k in ("wall_s", "maximum_batch_s", "peak_working_bytes"))
        ensure(0 < wall and 0 < peak < 900*1024**2, "recorded working set")
        if "recovery" in value:
            duration = recovery_record(value, primary)
        else:
            ensure(isinstance(longest, (float, int)) and 0 < longest < 145 and longest <= wall,
                   "resource guard")
            duration = f"{longest:.3f}"
        rows.append(line(label, f"{paid:,}", f"{replay:,}", f"{wall:,.3f}", duration, f"{peak:,}"))
    ensure(record["enrolled_practice"] == sum(c[1] for c in phases)
           and record["regenerated_practice"] == sum(c[2] for c in phases)
           and abs(record["measured_phase_seconds"]-sum(r["wall_s"] for r in record["phases"])) < 0.000002,
           "incorrect effort total")
    return rows


def teacher_cost(receipt):
    """Render only initial practice. Donated courses come from the same live runs."""
    n = 36*20
    steps = n*40000
    ensure(receipt["primary"] == dict(splits=36, students=n, dyads=n//2, steps_per_student_arm=40000,
           live=steps, peer=steps, independent=2*steps, reused_live_donors=n, extra_donors=0,
           extra_schedule_steps=0, extra_probe_steps=0) and
           receipt["exploratory"] == dict(students_reused=n, clock=steps), "unexpected donor expense")
    paid = [r for r in receipt["phases"] if r["independent"]]
    ensure([r["phase"] for r in paid] == ["training", "clock"] and
           [r["independent"] for r in paid] == [2*steps, steps] and
           all(not r["regeneration"] for r in paid), "expected two original practice stages")
    rows = []
    for course in ("live", "peer", "clock"):
        term = paid[1 if course == "clock" else 0]["arms"][course]
        ensure(term["steps"] == steps, "different billed steps")
        rows.append(line(course, *(f"{term[k]:,.3f}" for k in ("training_s", "teacher_s", "transcript_s"))))
    return rows


def require_lines(text, expected, name):
    """Require full table rows once, without imposing an order on translated prose."""
    lines = text.splitlines()
    for row in expected:
        ensure(lines.count(row) == 1, "missing or repeated row in "+name+" "+row)


def crosscheck(root, tables, new):
    for suffix in (".md", ".zh-CN.md"):
        entry = "README"+suffix
        top = (root / entry).read_text(encoding="utf8").split("## 032 ·", 1)[0]
        require_lines(top, tables["primary"], entry)
        path = "docs/replication-results"+suffix
        article = (root / path).read_text(encoding="utf8")
        for name, rows in tables.items():
            if name in ("effort", "teacher_cost"):
                appendix = "docs/replication-validation"+suffix
                require_lines((root / appendix).read_text(encoding="utf8"), rows, appendix)
            else:
                require_lines(article, rows, path)
    changes = (root / "CHANGELOG.md").read_text(encoding="utf8").split("## 032 ·", 1)[0]
    for value in (number(new["live"], ep.FULL), number(new["peer"], ep.FULL),
                  *(diff(x, ep.FULL) for x in (new["delta"], *new["interval"]))):
        ensure(value in changes, "missing changelog reading "+value)


def contributions(panel, audit, point):
    """Each losing priority receives a fraction of one discordant position."""
    den = ep.FULL*60
    verify = audit["by_winner"]
    keys = ("absent", "unique", "tied_with_safe_alternative", "tied_without_safe_alternative")
    ensure(audit["panel"] == panel and audit["denominator"] == ep.FULL and audit["scale"] == 60
           and tuple(audit["partitions"]["mask_classes"]) == keys, "different failure audit")
    values = []
    for key in keys:
        a, b = [verify[arm]["weighted_mass"][key] for arm in ("live", "peer")]
        ensure(min(a, b) >= 0 and a-b == audit["signed"][key], "different failure weight")
        values.append(a-b)
    for label, arm in (("a_only", "live"), ("b_only", "peer")):
        ensure(sum(verify[arm]["weighted_mass"][key] for key in keys) == 60*point[label],
               "wrong discordance mass")
    ensure(sum(values) == 60*point["delta"], "failure contributions changed the endpoint")
    return line(panel, *(diff(v, den) for v in values), diff(point["delta"], ep.FULL))


def omission_tables(panel, sizes, rows, stress, point):
    original = rows["original"]
    ensure(rows["panel"] == panel and original["denominator"] == ep.FULL and
           original["net"] == point["delta"] and original["signs"] == point["signs"],
           "different omission baseline")
    single = []
    for key, n in sizes.items():
        group = rows[key]
        lo, wins, both = (group[k] for k in ("positive_lower", "at_least_27", "joint"))
        ensure(n == group["n"] and max(lo, wins) <= n and
               max(0, lo+wins-n) <= both <= min(lo, wins), "invalid omission coverage")
        single.append(line(panel+" · "+key, f"{n:,}", f"{lo:,}", f"{wins:,}", f"{both:,}"))
    data = stress[panel]
    scale = stress["denominator"]
    cases, bound = data["scenarios"], data["simultaneous"]
    depth = cases["below_27"]["cost"]
    prices = data["minimum_by_omissions"]
    crossing = next((j for j, v in enumerate(prices) if v <= 0), None)
    ensure(stress["practice_recalculated"] is False and len(prices) == 325 and
           prices[0]*ep.FULL == point["delta"]*scale and sorted(prices, reverse=True) == prices
           and cases["below_27"]["signs"][0] == 26 and bound["cap"] == depth-1
           and crossing == cases.get("nonpositive", {}).get("cost"), "different stress result")
    several = line(panel, depth, crossing if crossing is not None else "—", bound["cap"],
                   diff(bound["lower_bound"], scale), tally(cases["one_per_split"]["signs"]))
    return single, several


def additional(data):
    def read(name):
        return json.loads((ROOT / "docs" / ("replication-"+name+".json")).read_bytes())
    stress = read("stress")
    masks, single, several = [], [], []
    for panel, n, point in (("SH", 1782, data["historical"]["primary"]),
                            ("NH", 1780, data["analysis"]["curves"][-1]["J"])):
        masks.append(contributions(panel, read("decisions-"+panel.lower()), point))
        rows, severe = omission_tables(panel, dict(coordinates=n, dyads=360),
                                      read("deletions-"+panel.lower()), stress, point)
        single.extend(rows)
        several.append(severe)
    return dict(masks=masks, single=single, several=several)


def check_report(folder, raw, totals, timer, *, supplemental=True):
    new, gates, words, pooled, tags = raw
    index = json.loads((folder / "replication_index.json").read_bytes())
    ensure(index["study"] == "1150" and index["version"] == "033"
           and index["evidence"] == tags["index.bin"], "report address")
    body = ep.verified(folder, "replication.json", index["outputs"]["replication.json"]["sha256"])
    data = json.loads(body)
    ep.compare(data["primary"], new, gates, words, tags)
    checks = [row["gate"] for row in data["primary"]["rows"]] + [data["primary"]["practice"]]
    for observed, actual in zip(checks, [*gates, pooled], strict=True):
        ensure(observed == dict(zip(CHECKS, actual, strict=True)) and
               all(type(x) is float for x in observed.values()), "practice field mismatch")
    ensure(data["primary"]["reason"] == "replicated" and data["primary"]["matched_splits"] == 36,
           "reported decision")
    roster = json.loads((ROOT / "configs/replication-roster.json").read_bytes())
    ensure(roster["identity"] == data["enrollment"], "different enrollment")
    scores, *_, checked = ep.receipts(ROOT, bytes.fromhex(data["program"]), timer.check)
    ensure(checked == tags, "primary evidence changed before student check")
    concentration.check(folder, index, data, roster["splits"], scores)
    page = ep.verified(folder, "replication.html", index["outputs"]["replication.html"]["sha256"])
    ensure(page.count(body.rstrip(b"\n")) == 1, "embedded report differs")
    static = page.decode("utf8").split("<noscript>", 1)[1].split("</noscript>", 1)[0]
    for metric in ("达到复现标准", "Replication criteria met", tally(new["signs"]),
                   number(new["live"], ep.FULL), number(new["peer"], ep.FULL),
                   *(diff(x, ep.FULL) for x in (new["delta"], *new["interval"]))):
        ensure(metric in static, "static summary metric "+metric)
    tables = follow_up(data, totals)
    tables["witnesses"] = witness_table(data["choices"]["witnesses"], roster["splits"])
    tables["clock_buckets"] = fixed_reading(timer, raw, totals, data)[0]
    tables.update(resampling_tables(data))
    if supplemental:
        tables.update(additional(data))
    receipt = json.loads((ROOT / "docs/replication-effort.json").read_bytes())
    ensure(receipt["program"] == data["program"], "different training program")
    tables["effort"] = expenses(receipt, data["independent"], data["clock"]["independent"])
    tables["teacher_cost"] = teacher_cost(receipt)
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    quick = parser.add_mutually_exclusive_group()
    quick.add_argument("--primary", action="store_true", help="read only the two primary studies")
    quick.add_argument("--fixed", action="store_true", help="check fixed-course pooled counts without a report")
    parser.add_argument("--show", action="store_true", help="show all article tables before checking the text")
    args = parser.parse_args()
    time = monotonic()
    timer = Budget(6, root=ROOT, start=time, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        tables, raw, totals = endpoints(timer)
        with timer.batch():
            if args.fixed:
                rows, control, gates = fixed_reading(timer, raw, totals)
                live = raw[0]["live"]
                print("Fixed control · bucket, live, fixed, slots, gap pp, contribution pp", *rows, sep="\n")
                print("Live", number(live, ep.FULL), "fixed", number(control, ep.FULL),
                      "gap", diff(live-control, ep.FULL), "pp. Pooled gates", dict(zip(CHECKS[:4], gates, strict=True)))
                print("Use the reconstructed split results for the interval and votes.")
            elif not args.primary:
                tables.update(check_report(ROOT / "report", raw, totals, timer))
            if args.show or args.primary:
                for name, rows in tables.items():
                    print(name, *rows, sep="\n")
            if not (args.primary or args.fixed):
                crosscheck(ROOT, tables, raw[0])
                print("Checked", sum(map(len, tables.values())), "article rows per language,",
                      "both README tables, the change log, static summary and embedded evidence.")
            print("Primary index", raw[-1]["index.bin"])
    print("Wall", round(monotonic()-time, 3), "s. Longest", round(timer.max_elapsed, 3),
          "s. Peak", working_set_peak(), "bytes")


if __name__ == "__main__":
    try:
        main()
    except Pause as reason:
        print(reason, file=sys.stderr)
        raise SystemExit(75)
