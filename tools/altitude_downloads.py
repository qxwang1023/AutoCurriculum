"""Audit 034 in the direction a reader uses it, from the downloaded files back to the data.

This tool does not import the table writer, the renderer, an analysis module or a strategy.
It checks accounting identities in addition to file hashes. A matching digest on its own
is not evidence of scientific correctness or provenance.
"""

import argparse
import csv
from fractions import Fraction
from hashlib import sha256
from html.parser import HTMLParser
from io import StringIO
from itertools import permutations
import json
from math import lcm
from pathlib import Path
from random import Random
import re
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools.altitude_mixtures import summary as mixtures
from tools.altitude_paths import all_sites, joint_sites, verify_examples

SIDES = ("live", "peer")
COHORTS = ("NH", "SH")
SIZES = {"original": 355, "bridge": 415, "high": 394}
PRIORITIES = tuple("P" + "".join(p) for p in permutations("012"))
PARTITIONS = set(("tick first_or_later row practice thrust height_at_loss safe_alternative_in_choice_set "
                  "timing_row_practice cause final_outcome bucket order direction initial_practice").split())
STAT = "denominator live peer delta live_percent peer_percent delta_pp wins ties losses low high low_pp high_pp unavailable"
LOCATION = "cohort band partition level positions "
LOSS = "flights weighted_flights units weighted_units".split()
PAIRS = "n weight live peer live_weight peer_weight both_zero both_zero_weight".split()
POINT = "height velocity fuel bucket slack n live peer both both_zero".split()
TIME = "step all_six any_six first gain loss".split()
COLUMNS = {
    "rates": "cohort band measure condition value " + STAT,
    "omissions": "cohort band omit value dyad removed_coordinates " + STAT,
    "coordinates": "cohort " + " ".join(POINT) + " live_only peer_only neither live_percent peer_percent delta_pp",
    "losses": LOCATION + "unit mass_denominator " +
              " ".join(a+"_"+k for a in SIDES for k in LOSS) + " net_units contribution_pp",
    "pairs": LOCATION + "denominator " + " ".join(PAIRS) + " contribution_pp",
    "curves": "cohort arm denominator " + " ".join(TIME + list(PRIORITIES)),
}
FILES = {"altitude_" + key + ".csv": key for key in COLUMNS}
PAGE, SOURCE, MANIFEST = "altitude.html", "altitude.json", "altitude_index.json"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def decode(raw):
    value = json.loads(raw)
    check(isinstance(value, dict) and raw == encode(value)+b"\n", "expected one canonical UTF-8 object")
    return value


def plain(path):
    return not path.is_symlink() and not getattr(path, "is_junction", lambda: False)()


def read(path, limit):
    check(plain(path.parent) and plain(path) and path.is_file() and path.stat().st_nlink == 1
          and 0 < path.stat().st_size <= limit, "missing or invalid file " + path.name)
    return path.read_bytes()


def pct(n, d, *, sign=False):
    """Exact integer round to nearest, ties to even, including a signed rounded zero."""
    check(type(n) is type(d) is int and d > 0 and abs(n) <= d, "invalid share")
    q, r = divmod(abs(n) * 100_000_000_000, d)
    if 2*r > d or (2*r == d and q % 2):
        q += 1
    prefix = "-" if n < 0 else "+" if sign and n else ""
    whole, decimal = divmod(q, 1_000_000_000)
    return f"{prefix}{whole}.{decimal:09d}"


class Page(HTMLParser):
    """Collect inert data, executable content, hash metadata and the fallback for offline use."""

    def __init__(self, raw):
        super().__init__(convert_charrefs=False)
        self.ids = set()
        self.parts = {}
        self.meta = {}
        self.opened = None
        self.styles = 0
        self.document = raw.decode("utf-8")
        self.feed(self.document)
        self.close()
        check(self.opened is None and set(self.parts) == {"report", "resources", "code", "style", "fallback"},
              "missing embedded section")

    def handle_starttag(self, tag, attrs):
        options = dict(attrs)
        check(len(options) == len(attrs) and not set(options) & {"src", "action", "srcset", "formaction"}
              and options.get("href", "#").startswith("#") and not any(k.startswith("on") for k in options)
              and tag not in {"object", "iframe", "base", "embed", "link", "form"}, "unexpected external content")
        if "id" in options:
            ident = options["id"]
            check(ident not in self.ids, "duplicate HTML id")
            self.ids.add(ident)
        part = None
        if tag == "meta":
            if "http-equiv" in options:
                check(options["http-equiv"].lower() == "content-security-policy", "unexpected header")
                self.record("policy", options["content"])
            if options.get("name") in {"report-sha256", "resources-sha256"}:
                self.record(options["name"], options["content"])
        elif tag == "script":
            if options:
                part = options.get("id")
                check(part in {"report", "resources"} and options.get("type") == "application/json",
                      "unknown script")
            else:
                part = "code"
        elif tag == "style":
            self.styles += 1
            if self.styles == 1:
                part = "style"
        elif tag == "article":
            part = "fallback"
        if part:
            check(part not in self.parts and self.opened is None, "duplicate or nested payload")
            self.parts[part] = ""
            self.opened = tag, part

    def record(self, key, value):
        check(key not in self.meta, "repeated meta")
        self.meta[key] = value

    def source_hash(self):
        """Undo the seven insertions, using the recovered payload and exact surrounding tags."""
        shell = self.document
        code = self.parts["code"]
        style = self.parts["style"]
        check(code.startswith("\n") and code.endswith("\n  "), "missing script boundary")
        for opening, closing, token in (("<article>", "</article>", "SUMMARY"),
                                        ("<style>", "</style>", "STYLE"),
                                        ("<script>\n", "\n  </script>", "SCRIPT")):
            i = shell.index(opening)+len(opening)
            j = shell.index(closing, i)
            shell = shell[:i]+"@@"+token+"@@"+shell[j:]
        for name in ("report", "resources"):
            key = name.upper()
            raw = self.parts[name]
            check(shell.count(raw) == 1 and raw.endswith("\n"), "unexpected data boundary")
            shell = shell.replace(raw, "@@"+key+"@@")
            value = self.meta[name+"-sha256"]
            check(shell.count(value) == 1, "ambiguous embedded checksum")
            shell = shell.replace(value, "@@"+key+"_HASH@@")
        return digest(encode([shell, style, code[1:-3]]))

    def handle_data(self, data):
        if self.opened is not None:
            self.parts[self.opened[1]] += data

    def handle_endtag(self, tag):
        if self.opened and tag == self.opened[0]:
            self.opened = None

    def extract(self, raw, data, index):
        directives = {k.strip() for k in self.meta["policy"].split(";")}
        check(self.styles == 2 and len(directives) == 8 and directives ==
              {"default-src 'none'", "connect-src 'none'", "base-uri 'none'", "form-action 'none'",
               "object-src 'none'", "script-src 'unsafe-inline'", "style-src 'unsafe-inline'", "img-src data:"},
              "different offline policy")
        check(self.parts["report"].encode() == raw and self.meta["report-sha256"] == digest(raw),
              "HTML and JSON differ")
        check(self.source_hash() == index["source"], "different offline source")
        resources = self.parts["resources"].encode()
        check(self.meta["resources-sha256"] == index["resources"] == digest(resources),
              "different resource digest")
        check("@import" not in self.parts["style"].lower() and "url(" not in self.parts["style"].lower()
              and not re.search(r"\b(?:eval|import|fetch|require|WebSocket|Worker|XMLHttpRequest)\s*\(",
                                self.parts["code"]), "non-local code")
        main = data["primary"]
        d = main["denominator"]
        lo, hi = main["bootstrap"]["interval"]
        for s in [pct(main[a], d)+"%" for a in SIDES] + [pct(main["delta"], d, sign=True),
                  "["+pct(lo, d, sign=True)+", "+pct(hi, d, sign=True)+"]", " / ".join(map(str, main["signs"]))]:
            check(self.parts["fallback"].count(s) >= 2, "missing value in bilingual static report")
        return decode(resources)


def big_integers(obj):
    """Use an explicit stack so no data-dependent JavaScript number conversion is needed."""
    pending = [([], obj)]
    pairs = {}
    while pending:
        path, value = pending.pop()
        if type(value) is int and abs(value) > 9_007_199_254_740_991:
            pairs[tuple(path)] = str(value)
        elif isinstance(value, (list, dict)):
            items = value.items() if isinstance(value, dict) else enumerate(value)
            pending.extend((path+[k], v) for k, v in items)
    return pairs


def check_roles(obj, roles, fixture):
    check(set(roles) == {f"{c}{i:02}" for c in COHORTS for i in range(1, 37)}
          and all(re.fullmatch("[a-f0-9]{64}", v) for v in roles.values()), "unexpected holdout set")
    if fixture:
        check("fixture" in obj and obj["fixture"] == obj["program"] == obj["checksum"]
              and obj["fixture"].startswith("ARTIFICIAL_"), "preview requires artificial data")
        return
    check("fixture" not in obj and obj["schema"] == 1 and
          digest(encode({k: v for k, v in obj.items() if k != "checksum"})) == obj["checksum"],
          "invalid released summary")
    for key, path in zip(COHORTS, ("configs/replication-roster.json", "runs/1100/manifest.json"), strict=True):
        panel = obj["panels"][key]
        check(obj["panel_sha256"][key] == digest(encode(panel)) and panel["cohort"] == key,
              "different panel")
        splits = json.loads(read(ROOT / path, 2_000_000))["splits"]
        for i in range(1, 37):
            name = key + f"{i:02}"
            check(roles[name] == splits[name]["files"]["sealed"]
                  and panel["enrollment"][name]["seed"] == splits[name]["seed"], "different holdout " + name)
    closed = json.loads(read(ROOT / "configs/altitude-closure.json", 8192))
    check(closed == obj["release"] == obj["primary"]["evidence"]["closure"]
          and closed["program"] == obj["program"], "different evidence closure")


def read_csv(key, raw):
    check(raw.endswith(b"\n") and b"\r" not in raw and b'"' not in raw and b"\x00" not in raw,
          "noncanonical CSV " + key)
    reader = csv.DictReader(StringIO(raw.decode("ascii"), newline=""), strict=True)
    check(reader.fieldnames == COLUMNS[key].split(), "unexpected columns " + key)
    rows = list(reader)
    check(rows and len(rows)+1 == raw.count(b"\n"), "missing or empty row " + key)
    for item in rows:
        check(None not in item and None not in item.values() and all(re.fullmatch(
            r"(?:[a-zA-Z0-9_(][a-zA-Z0-9_./|() -]*|-[0-9]+(?:\.[0-9]+)?)?", v) for v in item.values()),
            "unsafe or malformed row " + key)
    return rows


def same(row, **expected):
    for key, value in expected.items():
        s = str(value) if value is not None else ""
        check(row[key] == s, "different " + key + " in " + "/".join(list(row.values())[:4]))


def keyed(rows, names):
    records = {tuple(x[n] for n in names.split()): x for x in rows}
    check(len(records) == len(rows), "duplicate lookup key")
    return records


def stat(row, value, size=36):
    if "unavailable" in value:
        check(value["unavailable"] in ("empty_bucket", "empty_condition") and not any(
            row[k] for k in STAT.split()[:-1]), "nonblank missing cell")
        same(row, unavailable=value["unavailable"])
        return
    a, b, d = [value[k] for k in ("live", "peer", "denominator")]
    check(0 <= min(a, b) <= max(a, b) <= d and value["delta"] == a-b, "inconsistent success")
    wins, ties, losses = value.get("signs", (None,)*3)
    if "signs" in value:
        check(wins+ties+losses == size and min(wins, ties, losses) >= 0, "sign count")
    lo, hi = value.get("interval", (None, None))
    if lo is not None:
        check(lo <= hi, "reversed interval")
    same(row, live=a, peer=b, denominator=d, delta=a-b, live_percent=pct(a, d), peer_percent=pct(b, d),
         delta_pp=pct(a-b, d), wins=wins, ties=ties, losses=losses, low=lo, high=hi,
         low_pp=pct(lo, d) if lo is not None else None, high_pp=pct(hi, d) if hi is not None else None,
         unavailable="")


def label(v):
    if isinstance(v, list):
        return "(" + "|".join(map(str, v)) + ")"
    return str(v) if v is not None else ""


def estimates(tables, obj):
    rates = keyed(tables["rates"], "cohort band measure condition value")
    omitted = keyed(tables["omissions"], "cohort band omit value dyad")
    for cohort in COHORTS:
        for band in SIZES:
            source = obj["panels"][cohort]["bands"][band]
            key = (cohort, band, "all_six")
            stat(rates.pop(key+("all", "")), source["overall"])
            for priority in PRIORITIES:
                stat(rates.pop((cohort, band, "one_order", "priority", priority)),
                     source["orders"][priority[1:]])
            for i, part in enumerate(source["buckets"], 1):
                check(part["bucket"] == i and part["width"] == source["widths"][i-1], "bucket label")
                stat(rates.pop(key+("bucket", str(i))), part["only"])
                row = omitted.pop((cohort, band, "bucket", str(i), ""))
                same(row, removed_coordinates=part["width"])
                stat(row, part["without"])
            for field, items in source["conditions"].items():
                for item in items:
                    stat(rates.pop(key+(field, label(item["value"]))), item)
            for field, items in source.get("omissions", {}).items():
                for item in items if isinstance(items, list) else [items]:
                    value = label(item.get("split", item.get("value")))
                    dyad = label(item.get("dyad"))
                    row = omitted.pop((cohort, band, field, value, dyad))
                    same(row, removed_coordinates=item.get("removed"))
                    stat(row, item, 35 if field == "split" else 36)
    main = obj["primary"]
    totals = {k: 0 for k in ("denominator", "live", "peer", "delta")}
    signs = [0, 0, 0]
    for i in range(1, 37):
        name = f"NH{i:02}"
        split = main["rows"][i-1]
        check(split["split"] == name, "unexpected main split")
        row = rates.pop(("NH", "high", "all_six", "split", name))
        stat(row, dict(split, denominator=main["split_denominator"]))
        for field in totals:
            totals[field] += int(row[field])
        signs[0 if int(row["delta"]) > 0 else 1 if int(row["delta"]) == 0 else 2] += 1
    checked = obj["panels"]["NH"]["bands"]["high"]["overall"]
    check(all(totals[k] == main[k] == checked[k] for k in totals) and signs == main["signs"] == checked["signs"]
          and checked["interval"] == main["bootstrap"]["interval"]
          and main["matched"] is True and main["matched_splits"] == 36, "different primary margins")
    lo, hi = checked["interval"]
    outcome = "gain" if lo > 0 and signs[0] >= 27 else "loss" if hi < 0 and signs[2] >= 27 else "unresolved"
    check(main["decision"] == outcome, "inconsistent primary decision")
    check(not rates and not omitted, "extra estimates")


def points(rows, panels):
    records = keyed(rows, "cohort height velocity fuel")
    grids = []
    for code in COHORTS:
        band = panels[code]["bands"]["high"]
        grid = band["coordinates"]
        check(grid["columns"] == POINT and len(grid["rows"]) == 394
              and band["widths"] == [58, 120, 96, 72, 48], "coordinate schema or coverage")
        tallies = [[0]*3 for _ in range(5)]
        paired = {k: [0, 0] for k in ("both", "live_only", "peer_only", "neither", "both_zero")}
        coords = {}
        for values in grid["rows"]:
            h, v, f, bucket, slack, n, live, peer, both, zero = values
            row = records.pop((code, str(h), str(v), str(f)))
            same(row, **dict(zip(POINT, values, strict=True)))
            neither = n-live-peer+both
            check(21 <= h <= 24 and -4 <= v <= 1 and 0 <= slack <= f <= 24
                  and bucket == 1+sum(slack < a for a in [14, 9, 5, 2]) and n == 720
                  and 0 <= zero <= neither and 0 <= both <= min(live, peer) <= max(live, peer) <= n,
                  "coordinate bounds")
            coords[h, v, f] = (bucket, slack)
            same(row, live_only=live-both, peer_only=peer-both, neither=neither, live_percent=pct(live, n),
                 peer_percent=pct(peer, n), delta_pp=pct(live-peer, n))
            b = bucket-1
            weight = 41760 // band["widths"][b]
            for k in paired:
                paired[k][0] += int(row[k])
                paired[k][1] += int(row[k])*weight
            for i, x in enumerate((n, live, peer)):
                tallies[b][i] += x
        for item, sums in zip(band["buckets"], tallies, strict=True):
            check(sums == [item["only"][k] for k in ("denominator", "live", "peer")], "bucket reconstruction")
        tabs = band["accounts"]["paired"]
        for k, value in paired.items():
            if k == "both_zero":
                check(value == [tabs["neither"][x] for x in ("both_zero", "both_zero_weight")], "both zero")
            else:
                check(value == [tabs[k]["n"], tabs[k]["weight"]], "pair reconstruction")
        grids.append(coords)
    check(not records and grids[0] == grids[1], "different coordinate sets")


def account_basis(band):
    """Recover all denominators and order margins from the 64 success masks."""
    acc = band["accounts"]
    n = 720*SIZES[band["label"]]
    d = 3600*lcm(*band["widths"])
    check(sum(band["widths"])*720 == n == acc["positions"] and acc["people"] == 720
          and d == acc["denominator"] == band["overall"]["denominator"] and acc["unit"] == 60
          and d*60 == acc["mass_denominator"], "accounting scale")
    result = {}
    for side in SIDES:
        a = acc["arms"][side]
        masks = a["masks"]
        check(len(masks) == 64 and list(map(sum, zip(*masks, strict=True))) == [n, d]
              and all(type(x) is int and x >= 0 for pair in masks for x in pair), "mask coverage")
        check(masks[63] == [a["success"], a["weighted_success"]]
              and masks[0] == [a["zero_of_six"], a["weighted_zero"]]
              and n-a["failed_positions"] == a["success"] and band["overall"][side] == masks[63][1],
              "order intersection")
        expected = [0, 0, 0, 0]
        for j, priority in enumerate(PRIORITIES):
            failures = [pair for m, pair in enumerate(masks) if not m & (1 << j)]
            for i in (0, 1):
                expected[i] += sum(pair[i] for pair in failures)
            check(band["orders"][priority[1:]][side] == d-sum(pair[1] for pair in failures),
                  "fixed priority reconstruction")
        for i in (0, 1):
            expected[i+2] = 60*sum(pair[i] for pair in masks[:63])
        check(expected == [a["failed"][key] for key in LOSS], "failure accounting")
        # Order multiplicity is descriptive. A mixed position contributes j/6 to the
        # uniform order mean and zero to the all-six response.
        for col, base in enumerate((n, d)):
            successes = [sum(pair[col] for mask, pair in enumerate(masks) if mask.bit_count() == j)
                         for j in range(7)]
            shared = sum(j*successes[j] for j in range(1,6))
            check(sum(successes) == base and 6*base-expected[col]-shared == 6*successes[6]
                  and successes[0] == masks[0][col] and successes[6] == masks[-1][col],
                  "incompatible single-order and all-six totals")
            if col == 1:
                check(sum(item[side] for item in band["orders"].values()) == 6*successes[6]+shared,
                      "different mean over fixed priorities")
        result[side] = expected
    return n, d, result


def physical_time(band, n, d, expected):
    """Check the two distinct clocks. Weight a position once and a failed priority by 60/k."""
    timing = band["timing"]
    acc = band["accounts"]
    first = band["opportunity"]["physical_first"]
    seen = set()
    counts = {k:[0, 0] for k in ("neither", "peer_only", "live_only", "both")}
    ticks = {arm:[[0, 0] for _ in range(25)] for arm in SIDES}
    for a, b, raw, w in timing["joint"]:
        check((a, b) not in seen and all(type(x) is int for x in [a, b, raw, w])
              and 0 <= min(a, b) <= max(a, b) <= 24 and w >= raw > 0, "invalid time pair")
        seen.add((a, b))
        kind = "both" if not a and not b else "live_only" if not a else "peer_only" if not b else "neither"
        for target in (counts[kind], ticks["live"][a], ticks["peer"][b]):
            target[0] += raw
            target[1] += w
    for k, group in counts.items():
        check(group == [acc["paired"][k][x] for x in ("n", "weight")], "time pair direction")
    check(first and set(first) <= {"never", *map(str,range(1,25))}
          and all(w >= raw > 0 for raw, w in first.values())
          and [sum(col) for col in zip(*first.values(), strict=True)] == [n, d], "physical envelope")
    for arm in SIDES:
        data = timing["arms"][arm]
        check(ticks[arm] == data["ticks"] and sum(data["earliest_units"].values()) == expected[arm][3]
              and sum(x for k,x in data["earliest_units"].items() if k.startswith("first/"))
              == ticks[arm][1][1]*60, "earliest-position clock")
        for col in (0, 1):
            potential = lost = 0
            for i in range(1, 25):
                potential += first.get(str(i), (0, 0))[col]
                lost += ticks[arm][i][col]
                check(lost <= potential, "observed failure before a physical loss was possible")
    by = band["opportunity"]["by"]
    check(set(by) == set(("barrier timing_barrier slack_at_loss spent_earlier time_charge fastest_offered "
                         "ticks_after_earliest fuel_deficit time_deficit thrust_barrier limiting_barrier").split()),
          "physical partition")
    for field, levels in by.items():
        for part in levels.values():
            check(part["net_units"] == part["peer"]["weighted_units"]-part["live"]["weighted_units"],
                  "physical net credit")
        for arm in SIDES:
            for j, key in enumerate(LOSS):
                values = [row[arm][key] for row in levels.values()]
                check(sum(values) == expected[arm][j] and all(type(x) is int and x >= 0 for x in values),
                      "nonconserving physical partition "+field)
    for axis, target in (("thrust", "thrust"), ("timing", "first_or_later"), ("limiting", None)):
        joint = by[axis+"_barrier"]
        for label, part in joint.items():
            left, right = label.split("/")
            check(right in by["barrier"] and (not target or left in acc["by"][target]), "missing joint level")
            if axis == "thrust":
                check(left != "0" or right in ("contact", "braking"), "unexpected free-fall loss")
                check(left != "2" or right not in ("contact", "braking"), "unexpected full-thrust loss")
            if axis == "limiting":
                check(left in ("fuel", "time", "equal") and (right not in ("time", "fuel") or left == right),
                      "unexpected binding constraint")
        for index, distribution in ((1, by["barrier"]), (0, acc["by"][target] if target else {})):
            for k, expected_row in distribution.items():
                items = [cell for label, cell in joint.items() if label.split("/")[index] == k]
                check(all(sum(item[arm][column] for item in items) == expected_row[arm][column]
                          for arm in SIDES for column in LOSS), "different joint margin")


def accounting(tables, panels, guard):
    losses = keyed(tables["losses"], "cohort band partition level")
    pairs = keyed(tables["pairs"], "cohort band partition level")
    for code in COHORTS:
        for name in SIZES:
            guard()
            band = panels[code]["bands"][name]
            n, d, expected = account_basis(band)
            physical_time(band, n, d, expected)
            acc = band["accounts"]
            difference = band["overall"]["live"]-band["overall"]["peer"]
            check(difference == acc["delta"] and set(acc["by"]) == PARTITIONS, "account partition")
            for field in PARTITIONS:
                amounts = {side: [0]*4 for side in SIDES}
                net = 0
                for level, item in acc["by"][field].items():
                    title = "P"+level if field == "order" else level
                    row = losses.pop((code, name, field, title))
                    delta = int(row["peer_weighted_units"])-int(row["live_weighted_units"])
                    same(row, positions=n, unit=60, mass_denominator=d*60, contribution_pp=pct(delta, d*60),
                         net_units=delta)
                    check(delta == item["net_units"], "incorrect sign")
                    net += delta
                    for side in SIDES:
                        for j, col in enumerate(LOSS):
                            value = int(row[side+"_"+col])
                            check(value == item[side][col] >= 0 and str(value) == row[side+"_"+col], "loss cell")
                            amounts[side][j] += value
                        if field == "order":
                            masks = acc["arms"][side]["masks"]
                            bit = 1 << PRIORITIES.index(title)
                            for i, key in enumerate(("units", "weighted_units")):
                                correct = sum((60//(6-m.bit_count()))*pair[i] for m, pair in enumerate(masks)
                                              if not m & bit)
                                check(item[side][key] == correct, "fractional loss share by priority")
                check(net == difference*60 and amounts == expected, "nonconserving partition " + field)
            for field in ("paired", "launch"):
                counts = {k: 0 for k in PAIRS}
                for level, item in acc[field].items():
                    row = pairs.pop((code, name, field, level))
                    gap = int(row["live_weight"]) - int(row["peer_weight"])
                    same(row, positions=n, denominator=d, contribution_pp=pct(gap, d), **item)
                    for col in PAIRS:
                        check(int(row[col]) >= 0, "negative paired count")
                        counts[col] += int(row[col])
                    if field == "paired":
                        check(level in {"both", "live_only", "peer_only", "neither"}, "unknown direction")
                        for side in SIDES:
                            all_pass = level in ("both", side+"_only")
                            check(item[side] == (item["n"] if all_pass else 0)
                                  and item[side+"_weight"] == (item["weight"] if all_pass else 0), "pair label")
                check(counts["n"] == n and counts["weight"] == d
                      and counts["both_zero"] == acc["paired"]["neither"]["both_zero"]
                      and counts["both_zero_weight"] == acc["paired"]["neither"]["both_zero_weight"]
                      and all(counts[a] == acc["arms"][a]["success"]
                              and counts[a+"_weight"] == band["overall"][a] for a in SIDES), "paired totals")
    check(not losses and not pairs, "extra accounting row")


def matched_heights(rows, panels):
    """Reconstruct the exploratory high-height alignment from the coordinate download alone."""
    for code in COHORTS:
        high = [row for row in rows if row["cohort"] == code]
        anchors = [row for row in high if row["height"] == "24"]
        summary = panels[code]["exploration"]["matched"]
        d = summary["denominator"]
        check(len(anchors) == 98 and summary["anchors"] == 70560 and d == 9072000
              and summary["people"] == 720 and summary["reference"] == 24
              and summary["widths"] == [14,30,24,18,12], "matched scale")
        for mode in ("fuel", "slack"):
            result = summary[mode]
            lookup = keyed(high, "height velocity "+mode)
            check(len(result["paired"]) == 8, "missing matched height")
            for h in range(21, 25):
                expected = [0,0,0,0]
                for ref in anchors:
                    row = lookup[str(h), ref["velocity"], ref[mode]]
                    weight = (180, 84, 105, 140, 210)[int(ref["bucket"])-1]
                    for k, title in enumerate(("neither", "live_only", "peer_only", "both")):
                        expected[k] += int(row[title])*weight
                check(sum(expected) == d and result["paired"][h-17] == expected,
                      "different matched coordinate margins")
            for side in SIDES:
                arm = result[side]
                histogram = arm["paths"]
                check(len(histogram) == 256 and [sum(c) for c in zip(*histogram, strict=True)] == [70560, d]
                      and all(84*n <= w <= 210*n for n, w in histogram)
                      and len(arm["heights"]) == 8, "different path dimensions")
                binary = {f"{i:08b}"[::-1]: cell[1] for i, cell in enumerate(histogram)}
                rise = sum(weight for path, weight in binary.items() if "01" in path)
                falling = sum(weight for path, weight in binary.items() if "10" in path and "01" not in path)
                check(arm["never"] == binary["00000000"] and arm["always"] == binary["11111111"]
                      and arm["any_rise"] == rise and arm["falls_once"] == falling
                      and rise+falling+arm["never"]+arm["always"] == d, "different height pattern")
                for i, cells in enumerate(result["paired"]):
                    row = arm["heights"][i]
                    hit = sum(w for path, w in binary.items() if path[i] == "1")
                    check(sum(cells) == d and row["height"] == 17+i and
                          hit == row["success"] == cells[3]+cells[1 if side == "live" else 2],
                          "different matched rates")
                    if i:
                        for field, pair in (("gained", "01"), ("lost", "10")):
                            check(row[field] == sum(w for p, w in binary.items() if p[i-1:i+1] == pair),
                                  "different paired switches")


def shared_positions(panel):
    """Reconcile the timing of joint failures with independent order, pair and support margins."""
    high = panel["bands"]["high"]
    trials = panel["exploration"]
    either = trials["shared"]
    by = either["by"]
    common = high["accounts"]["paired"]["neither"]
    expected = [common[k] for k in ("n", "weight", "both_zero", "both_zero_weight")]
    check(either["columns"] == ["positions", "weight", "both_zero", "both_zero_weight"]
          and either["positions"] == 283680 and either["denominator"] == 150336000
          and either["neither"] == expected, "different joint failures")
    names = ("live_tick", "peer_tick", "either_tick", "same_tick", "empty_tick")
    check(set(by) == {"overlap", "prefix", *names} and set(by["overlap"]) == set(map(str,range(7)))
          and set(by["prefix"]) == {"disjoint","early_split","boundary_split","same_action","empty_prefix"},
          "missing common path groups")
    for table in by.values():
        check(all(0 <= z <= n <= w and z <= g <= w and n-z <= w-g for n,w,z,g in table.values())
              and list(map(sum,zip(*table.values(),strict=True))) == expected, "missing joint exposure")
    check(by["overlap"]["6"] == expected[2:]*2 and by["overlap"]["0"] == by["prefix"]["disjoint"],
          "incompatible shared priority counts")
    disjoint = high["timing"]["neither"]["disjoint_failures"]
    check(by["overlap"]["0"][:2] == [disjoint["positions"],disjoint["weight"]], "shared priority coverage")
    for k in names:
        check(set(by[k]) == set(map(str,range(25))), "joint time grid")
    for col in range(4):
        total = expected[col]
        prefix = by["prefix"]
        blank = prefix["empty_prefix"][col]
        check(blank == total-by["empty_tick"]["0"][col]
              and blank+prefix["same_action"][col] == total-by["same_tick"]["0"][col]
              and all(by[name]["0"][col] == 0 for name in names[:3]), "joint path timing")
        partial = [0]*5
        for i in range(1,25):
            for j,k in enumerate(names):
                partial[j] += by[k][str(i)][col]
            x,y,any_loss,matching,forced = partial
            check(forced <= matching <= min(x,y) <= max(x,y) <= any_loss <= x+y,
                  "incompatible cumulative joint loss times")
            if col<2:
                pair = [item for item in high["timing"]["joint"] if min(item[:2])>0]
                margins = [sum(t[2+col] for t in pair if time(*t[:2])<=i)
                           for time in (lambda l,r:l, lambda l,r:r, min)]
                check(margins == partial[:3], "different joint time distribution")
    for arm in SIDES:
        levels = trials["support"]["arms"][arm]["total"]
        for j,suffix in enumerate(("", "_weight")):
            check(levels["forced_by_support"+suffix] <= by["prefix"]["empty_prefix"][j]
                  <= levels["forced_empty"+suffix], "incompatible support bound")


def band_margins(band, rows):
    """Turn per-split total and B5 contributions into exact five- and four-bucket rates."""
    d = rows["split_denominator"]
    fifth = band["buckets"][-1]
    check(len(rows["rows"]) == 36 and d == 100*lcm(*band["widths"]), "band split count or scale")
    result = []
    for row in rows["rows"]:
        check(len(row) == 4 and all(type(n) is int for n in row), "invalid split projection")
        a, b, x, y = (Fraction(value, d) for value in row)
        p = (a-x)*5/4
        q = (b-y)*5/4
        for share, rest in ((5*x, p), (5*y, q)):
            check(0 <= share <= 1 and 0 <= rest <= 1 and
                  (share*20*band["widths"][-1]).denominator == 1, "out-of-range fifth or four buckets")
        result.append(dict(live=a, peer=b, gap=a-b, fifth_contribution=x-y, without_fifth=p-q))
    for i, arm in enumerate(SIDES):
        total = sum(r[i] for r in rows["rows"])
        part = sum(r[i+2] for r in rows["rows"])
        for item, actual in ((band["overall"], Fraction(total, 36*d)), (fifth["only"], Fraction(5*part, 36*d)),
                             (fifth["without"], Fraction(5*(total-part), 4*36*d))):
            check(actual == Fraction(item[arm], item["denominator"]), "inconsistent band marginal")
    return result


def sampled_bounds(changes, samples, guard):
    """Resample changes from the public rows. Use a reduced scale independent of the writer."""
    factor = lcm(*(value.denominator for value in changes))
    ticks = [int(x*factor) for x in changes]
    values = []
    for i, draw in enumerate(samples):
        if i % 2048 == 0:
            guard()
        values.append(sum(ticks[k] for k in draw))
    values.sort()
    return [Fraction(values[index], 36*factor) for index in [1599, 62400]]


def band_changes(obj, guard):
    stream = Random(2612281149)
    samples = []
    for i in range(64000):
        if i % 2048 == 0:
            guard()
        samples.append(bytes(stream.choices(range(36), k=36)))
    check(digest(b"".join(samples)) == "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f",
          "wrong bootstrap schedule")
    for code in COHORTS:
        panel = obj["panels"][code]
        results = panel["exploration"]["changes"]
        check(results["intervals"] == 10 and results["direction"] == "high_minus_reference"
              and results["columns"] == ["live", "peer", "fifth_live_contribution", "fifth_peer_contribution"]
              and set(results["against"]) == {"original", "bridge"}
              and set(results["bands"]) == set(SIZES), "missing change projection")
        values = {k: band_margins(panel["bands"][k], results["bands"][k]) for k in SIZES}
        if code == "NH":
            for high, primary in zip(values["high"], obj["primary"]["rows"], strict=True):
                check(all(high[k] == Fraction(primary[k], obj["primary"]["split_denominator"]) for k in SIDES),
                      "different NH split projection")
        for ref, table in results["against"].items():
            check(set(table) == set(values[ref][0]), "missing change series")
            for measure, data in table.items():
                changes = [b[measure]-a[measure] for a, b in zip(values[ref], values["high"], strict=True)]
                signs = [sum(x > 0 for x in changes), changes.count(0), sum(x < 0 for x in changes)]
                check(sum(changes)/36 == Fraction(data["delta"], data["denominator"])
                      and data["signs"] == signs and data["no_variation"] == (len(set(changes)) == 1)
                      and "decision" not in data, "different mean change or signs")
                check(sampled_bounds(changes, samples, guard)
                      == [Fraction(x, data["denominator"]) for x in data["interval"]], "change interval")


def curves(rows, panels):
    records = keyed(rows, "cohort arm step")
    for key in COHORTS:
        high = panels[key]["bands"]["high"]
        d = high["overall"]["denominator"]
        for side in SIDES:
            source = panels[key]["exploration"]["curves"][side]
            check(len(source["frames"]) == 21 and source["denominator"] == d, "curve length")
            previous = ever = 0
            visits = []
            for i in range(21):
                row = records.pop((key, side, str(i*2000)))
                frame = source["frames"][i]
                orders = [int(row[p]) for p in PRIORITIES]
                same(row, denominator=d, **{k: frame[k] for k in TIME},
                     **dict(zip(PRIORITIES, frame["orders"], strict=True)))
                current, some, first, gain, loss = [int(row[k]) for k in TIME[1:]]
                check(0 <= first <= gain <= d-previous and first <= d-ever and 0 <= loss <= previous
                      and previous + gain - loss == current
                      and 0 <= current <= min(orders) <= max(orders) <= some <= d, "curve step")
                previous = current
                ever += first
                visits.append(current)
            captures = source["captures"]
            check(ever == captures["ever_all"] == previous+captures["ever_then_missed_final"]
                  and first == captures["new_at_final"] and previous == high["overall"][side]
                  and captures["all_last_five"] <= min(visits[-5:])
                  and some == d-high["accounts"]["arms"][side]["weighted_zero"]
                  and orders == [high["orders"][p[1:]][side] for p in PRIORITIES], "curve endpoint")
    check(not records, "unknown frame")


def audit(folder, guard, *, fixture=False, show_mixtures=False, show_sites=False):
    """Verify all nine local files. No network, artifact creation or use of a browser here."""
    check(plain(folder) and folder.is_dir(), "invalid report folder")
    index = decode(read(folder/MANIFEST, 16384))
    filenames = set(FILES) | {SOURCE, PAGE}
    check(index["study"] == "1151" and index["version"] == "034" and index["schema"] == 1
          and set(index["outputs"]) == filenames and set(index["rows"]) == set(FILES), "wrong file index")
    raw = {}
    for name in sorted(filenames):
        guard()
        limit = 13_000_000 if name == PAGE else 4_500_000 if name == SOURCE else 1_000_000
        raw[name] = read(folder/name, limit)
        check(index["outputs"][name] == {"sha256": digest(raw[name]), "bytes": len(raw[name])},
              "different file " + name)
    data = decode(raw[SOURCE])
    check(set(data["panels"]) == set(COHORTS) and all(index[k] == data[k] for k in
          ("study", "version", "program", "analysis", "checksum")), "index and report mismatch")
    check(b"\r" not in raw[PAGE] and b"@@" not in raw[PAGE], "unresolved page")
    page = Page(raw[PAGE])
    resources = page.extract(raw[SOURCE], data, index)
    guard()
    check(set(resources) == {"schema", "numbers", "tables", "holdouts"} and resources["schema"] == 1
          and set(resources["tables"]) == set(FILES), "wrong resource list")
    corrected = {tuple(p): value for p, value in resources["numbers"]}
    check(len(corrected) == len(resources["numbers"]) and corrected == big_integers(data),
          "unrecoverable JavaScript integers")
    check_roles(data, resources["holdouts"], fixture)
    tables = {}
    for name, key in FILES.items():
        guard()
        rows = read_csv(key, raw[name])
        check(resources["tables"][name] == dict(sha256=digest(raw[name]), text=raw[name].decode("ascii"),
                                               rows=len(rows)) and index["rows"][name] == len(rows),
              "browser download mismatch " + key)
        tables[key] = rows
    guard()
    estimates(tables, data)
    points(tables["coordinates"], data["panels"])
    matched_heights(tables["coordinates"], data["panels"])
    for panel in data["panels"].values():
        shared_positions(panel)
    band_changes(data, guard)
    accounting(tables, data["panels"], guard)
    curves(tables["curves"], data["panels"])
    guard()
    paths = verify_examples(data, guard)
    sensitivity = {}
    possible = all_sites(guard)
    locations = {}
    for code in COHORTS:
        guard()
        locations[code] = joint_sites(data["panels"][code], possible)
        band = data["panels"][code]["bands"]["high"]
        fifth = band["buckets"][4]
        result = mixtures(tables["coordinates"], code)
        for key, item in [("design", band["overall"]), ("other_four", fifth["without"]),
                          ("fifth", fifth["only"])]:
            check(Fraction(result[key]) == Fraction(item["delta"], item["denominator"]), "mixture " + key)
        sensitivity[code] = result
    guard()
    return {"files": len(filenames)+1, "tables": {k: len(v) for k, v in tables.items()},
            **({"exploratory_proportions": sensitivity} if show_mixtures else {}),
            "possible_sites": len(possible),
            **({"joint_earliest": locations} if show_sites else {}),
            "paths": paths,
            "integers": len(corrected), "loss_partitions": len(COHORTS)*len(SIZES)*len(PARTITIONS),
            "physical_partitions": 11*len(COHORTS)*len(SIZES), "change_intervals": 10*len(COHORTS)}


class Clock(ReplayBudget):
    def check(self):
        super().check()
        if self.outer_end is not None and monotonic() >= self.outer_end - 15:
            raise Pause("145 s audit batch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mixtures", action="store_true", help="show exploratory bounds as exact proportions")
    parser.add_argument("--sites", action="store_true", help="show leading locations of joint failures")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--preview", action="store_true", help="only inspect the artificial UI fixture")
    source.add_argument("--candidate", action="store_true", help="inspect staged assets with signed report data")
    opt = parser.parse_args()
    start = monotonic()
    timer = Clock(minutes=5, start=start, allow_acceptance=True)
    timer.folder = ROOT/"runs"/"1151"
    folder = ROOT/"report"
    if opt.preview or opt.candidate:
        folder = ROOT/".work"/"altitude-browser"/("preview" if opt.preview else "release")
        check(folder.resolve() == folder and plain(folder.parent), "invalid preview path")
    with exclusive():
        timer.begin()
        with timer.batch():
            if opt.candidate:
                check(read(folder/SOURCE, 4_500_000) == read(ROOT/"report"/SOURCE, 4_500_000),
                      "unexpected staged report")
            result = audit(folder, timer.check, fixture=opt.preview, show_mixtures=opt.mixtures, show_sites=opt.sites)
    print("Artificial fixture only" if opt.preview else "034 candidate" if opt.candidate else "034 download audit",
          result)
    print("Seconds", round(monotonic()-start, 3), "| longest s", round(timer.max_elapsed, 3),
          "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
