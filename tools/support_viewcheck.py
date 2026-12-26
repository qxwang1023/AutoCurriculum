"""Match the portable viewer and its downloaded evidence to the two score archives.

No teacher, simulator, launch solver, Q function or report generator is used.
"""
import os

for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from base64 import b64decode
from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path
from statistics import fmean
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import hash_file
from autocurriculum.runtime import exclusive, working_set_peak
from tools.support_crosscheck import TARGETS, certified, close, require


REPORT = ROOT/"report"
SUMMARY = "support.json"
PUBLICATION = "support_ready.json"
CONTENT = "support.html"


def read_table(stem):
    with (REPORT/f"support_{stem}.csv").open(encoding="utf8", newline="") as source:
        rows = csv.DictReader(source)
        for d in rows:
            require(None not in d and None not in d.values(), "irregular "+stem+" table")
            yield d


def publication(timer):
    locks = {k: hash_file(ROOT/"runs"/k/"lock.json") for k in ("1142", "1143")}
    for number in locks:
        folder = ROOT/"runs"/number
        index = certified(folder/"scores.json")
        require(index["locks"] == locks and set(index["files"]) == set(certified(folder/"lock.json")["files"]),
                "both complete observation archives are required")
    ready = certified(REPORT/PUBLICATION)
    data = certified(REPORT/SUMMARY, ready["files"][SUMMARY])
    require(set(ready["files"]) == {CONTENT, SUMMARY, *data["downloads"]}, "unexpected assets")
    for name, sha in ready["files"].items():
        timer.between()
        require(Path(name).name == name and name.startswith("support") and hash_file(REPORT/name) == sha,
                "asset mismatch "+name)
    html = (REPORT/CONTENT).read_text(encoding="utf8")
    payload = json.loads(html.split('<script id="payload" type="application/json">')[1].split("</script>")[0])
    expected = {SUMMARY, *data["downloads"]}
    require(set(payload["attachments"]) == expected, "missing evidence downloads")
    for key in expected:
        timer.between()
        attached = zlib.decompress(b64decode(payload["attachments"][key], validate=True))
        require(attached == (REPORT/key).read_bytes(), "embedded download differs from "+key)
    for k, v in data.items():
        if k != "panels":
            require(v == payload[k], "embedded summary differs from "+k)
    for panel in ("SH", "SC"):
        essential = {"number", "methods", "table", "match", "tests", "effects", "verdict",
                     "cases", "deletion", "by_split", "lessons", "diagnostics"}
        study = data["panels"][panel]
        require(payload["panels"][panel] == {k: study[k] for k in essential},
                "summary and downloaded data differ")
    return data, payload["replay"]


def chosen(mask):
    return next((j for j in range(3) if int(mask) & 2**j), 0)


def kind(mask):
    return "strict" if int(mask) in (1, 2, 4) else "tie" if int(mask) else "unvisited"


def teaching(r, arm):
    require(r["method"] == arm and 0 <= r["choices_changed"] <= r["late_menus"] <= r["draws"],
            "missing teaching evidence")
    inspected = 0
    for name, e in r["examples"].items():
        cost = []
        if name == "uniform":
            require(e["gate"] >= e["threshold"] and not e["menu"] and e["index"] == e["proposed"],
                    "uniform draw was replaced")
            continue
        require(e["gate"] < e["threshold"] and len(e["menu"]) == 24, "unexpected review size")
        require(len({v["index"] for v in e["menu"]}) == 24, "duplicate review index")
        for item in e["menu"]:
            inspected += 1
            if not item["known"]:
                require("origin" not in item and "q" not in item, "unseen coordinates disclosed")
                expected = base = -1
            elif e["t"] < 8000:
                expected = base = -2 if item["cue"] == "link" else item["coasts"]
            else:
                best = max(range(len(item["q"])), key=item["q"].__getitem__)
                require(best == item["best"], "reported action preference changed")
                lengths = [k if k else 25 for k in item["shortest"]]
                conflict = lengths[best] > min(lengths)
                expected = item["coasts"]*(1 if conflict else 4)
                base = item["coasts"]
                require(conflict == (item["cue"] == "duration"), "incorrect duration cue")
            require((expected, base) == (item["cost"], item["base"]), "incorrect lesson cost")
            cost.append((expected, base, item["index"]))
        require(min(cost, key=lambda v: v[0])[2] == e["index"]
                and min(cost, key=lambda v: v[1])[2] == e["alternate"], "different review choice")
    return inspected


def trace_evidence(r, student, masks, hits, start):
    scores, visits = student
    h, v, f = start
    mask = int(masks[0])
    selected = chosen(mask)
    flags = [int(x) for x in (r["mask"], r["thrust"], r["landed"], r["h"], r["v"], r["f"])]
    require(flags == [mask, selected, int(hits), h, v, f] and r["kind"] == kind(mask), "incorrect launch data")
    csv_scores = [float(r["Q"+str(a)]) if r["Q"+str(a)] else None for a in range(3)]
    require(csv_scores == (scores or [None]*3), "different Q values")
    if scores:
        require(mask == sum(2**j for j, value in enumerate(scores) if value == max(scores)),
                "maximum reported incorrectly")
    else:
        require(not mask and not visits, "empty Q support")
    require(r["fuel/action/count"] == "|".join(f"{q}/{a}/{n}" for q, a, n in visits),
            "different action census")
    totals = [sum(n for _, _, n in visits), sum(n for q, _, n in visits if q == f),
              sum(n for q, a, n in visits if a == selected),
              sum(n for q, a, n in visits if a == selected and q == f)]
    labels = ("visits", "at_same_fuel", "tried_selected", "tried_selected_at_same_fuel")
    require(totals == [int(r[k]) for k in labels], "different visit counts")


def dict_by(source, signature):
    d = {}
    for r in source:
        key = signature(r)
        require(key not in d, "duplicated row")
        d[key] = r
    return d


def identity(r):
    return r["split"], int(r["seed"]), r["method"]


def compare_trace(traces, seat, saved, seen):
    flags, _, _, flights, _ = saved
    require(len(traces) == len(flights) == (21 if seat == 0 else 1), "incomplete timeline")
    n = steps = 0
    for j, (ids, group) in enumerate(zip(traces, flights, strict=True), 21-len(traces)):
        hits = flags[355*j+320:355*(j+1)]
        for ref, masks, ok in zip(ids, group, hits, strict=True):
            require(type(ref) is int and 0 <= ref < len(seen["entries"]), "invalid dictionary pointer")
            require(seen["entries"][ref] == ok+masks, "recorded and embedded flight differ")
            seen["indices"].add(ref)
            n += 1
            steps += len(masks)
    return n, steps


def replay(timer, data, atlases):
    registration = certified(ROOT/"runs/1100/manifest.json", field="identity")
    evidence = dict_by(read_table("evidence"), lambda x: (*identity(x), int(x["h"])))
    members = dict_by(read_table("students"), identity)
    counts = Counter()
    for panel, number in (("SH", "1142"), ("SC", "1143")):
        timer.between()
        report = data["panels"][panel]
        source = ROOT/"runs"/number
        proof = certified(source/"lock.json")
        index = certified(source/"scores.json")
        enrollment = certified(source/"manifest.json", field="identity")
        cfg = certified(source/"config.json", enrollment["config"], None)
        lesson = certified(source/"lessons.json.gz")
        require(report["lessons"] == lesson and lesson["lock"] == hash_file(source/"lock.json"),
                "inconsistent lesson examples")
        for method, info in lesson["arms"].items():
            counts["menu_entries"] += teaching(info, method)
        atlas = atlases[panel]
        roster = atlas["roster"]
        require(list(roster) == list(cfg["splits"]), "changed split order")
        observed = {"entries": atlas["dictionary"], "indices": set()}
        for split, ids in cfg["splits"].items():
            timer.between()
            assigned = registration["splits"][split]
            starts = certified(ROOT/"runs/1100"/split/"sealed.json.gz", assigned["archives"]["sealed"], None)[4]
            browser = roster[split]
            require(browser["starts"] == starts and ids == browser["seeds"]
                    and set(browser["flights"]) == set(cfg["order"]), "alternative population")
            if panel == "SH":
                require(not browser["support"], "unexpected evidence on SH")
            for at in range(0, len(ids), 2):
                timer.between()
                pair = ids[at:at+2]
                key = f"{split}-{pair[0]}-{pair[1]}"
                obs = certified(source/"sealed"/(key+".json.gz"), index["files"][key])
                receipt = certified(source/"receipts"/(key+".json"), proof["files"][key], None)
                raw = certified(source/"batches"/(key+".json.gz"), receipt["hash"], None)
                expected = [(m, seed) for m in cfg["order"] for seed in pair]
                require(len(expected) == len(obs["results"]) == len(raw["rows"]), "unequal batch coverage")
                for i, (m, seed) in enumerate(expected):
                    member = members.pop((split, seed, m))
                    row = raw["rows"][i]
                    require(int(member["dyad_first"]) == pair[0] and int(member["cut_steps"]) == row[2]
                            and int(member["distinct"]) == row[3] and int(member["training_wins"]) == sum(row[4])
                            and int(member["explored"]) == row[5], "training counters changed")
                    cost, teacher, audit = receipt["costs"][i]
                    for field, val in (("teacher_seconds", teacher), ("training_seconds", cost),
                                       ("audit_seconds", audit-cost)):
                        close(float(member[field]), val)
                    seat = ids.index(seed)
                    saved = obs["results"][i]
                    n, moves = compare_trace(browser["flights"][m][seat], seat, saved, observed)
                    counts["flights"] += n
                    counts["moves"] += moves
                    counts["students"] += 1
                    if panel == "SC":
                        support = browser["support"][m][seat]
                        require(raw["support"][i] == support, "training support differs")
                        for target, item in zip(TARGETS, support, strict=True):
                            k = starts.index(target)
                            evidence_row = evidence.pop((split, seed, m, target[0]))
                            trace_evidence(evidence_row, item, saved[3][-1][k], saved[0][-35+k], target)
                            counts["support_rows"] += 1
        require(len(observed["indices"]) == len(observed["entries"]) == len(set(observed["entries"])),
                "unused or duplicate flight dictionary entries")
    require(not members and not evidence, "rows omitted from viewer")
    return counts

def footprints(timer, data, atlases):
    records = dict_by(read_table("turns"),
                      lambda e: (e["split"], int(e["seed"]), e["left"], e["right"], int(e["launch_index"])))
    errors = dict_by(read_table("errors"), lambda e: (*identity(e), int(e["h"]), int(e["v"]), int(e["f"])))
    count = 0
    for panel, atlas in atlases.items():
        for s, r in atlas["roster"].items():
            timer.between()
            for pair in data["panels"][panel]["match"]:
                a, b = pair.split("-")
                for index, seed in enumerate(r["seeds"]):
                    first = r["flights"][a][index][-1]
                    second = r["flights"][b][index][-1]
                    for j, (x, y) in enumerate(zip(first, second, strict=True)):
                        l, o = atlas["dictionary"][x], atlas["dictionary"][y]
                        if l[0] == o[0]:
                            continue
                        if l[0] == "1":
                            win, lose = a, b
                        else:
                            win, lose, l, o = b, a, o, l
                        entry = records.pop((s, seed, a, b, j))
                        origin = r["starts"][j]
                        bad = errors[s, seed, lose, *origin]
                        require((entry["winner"], entry["loser"]) == (win, lose)
                                and [int(entry[k]) for k in ("h", "v", "f")] == origin, "wrong outcome pairing")
                        h, v, f = origin
                        k = 1
                        while chosen(l[k]) == chosen(o[k]):
                            a0 = chosen(l[k])
                            f -= a0
                            v += a0-1
                            h += v
                            k += 1
                        wrong = int(bad["at"])
                        require(k <= wrong == int(entry["first_irreversible"]) and int(entry["at"]) == k
                                and (entry["immediate"] == "1") == (k == wrong), "incorrect divergence time")
                        require([int(entry["before_"+q]) for q in ("h", "v", "f")] == [h, v, f],
                                "wrong divergence state")
                        for who, code in (("winner", l[k]), ("loser", o[k])):
                            require(entry[who+"_kind"] == kind(code) and entry[who+"_mask"] == code
                                    and int(entry[who+"_action"]) == chosen(code), "incorrect first decision")
                        if wrong == k:
                            require(str(chosen(l[k])) in bad["still_viable_actions"] and
                                    str(chosen(o[k])) not in bad["still_viable_actions"], "invalid irreversible move")
                        count += 1
    require(not records, "unverified divergence")
    return count


def diagnostics(timer, data):
    tables = {k: list(read_table(k)) for k in ("timeline", "buckets", "splits", "primary", "practice")}
    expected = Counter()
    for panel, info in data["panels"].items():
        timer.between()
        expected["primary"] += len(info["tests"])
        n = len(info["by_split"]["clock"])
        for a, b, k in info["tests"]:
            d = info["effects"][a+"-"+b][k]
            row, = [r for r in tables["primary"] if (r["panel"], r["left"], r["right"], r["metric"]) ==
                    (panel, a, b, k)]
            require(Fraction(row["exact_fraction"]) == Fraction(d["exact_mean"]) and row["verdict"] == d["verdict"],
                    "changed primary table")
            for name, label in (("mean", "estimate"), ("low", "low95"), ("high", "high95"),
                                ("adjusted_low", "adjusted_low"), ("adjusted_high", "adjusted_high")):
                close(d[name], float(row[label]))
        for pair, check in info["match"].items():
            timer.between()
            a, b = pair.split("-")
            expected.update(timeline=21, buckets=5, splits=n, practice=n+1)
            analysis = info["diagnostics"]["comparisons"][pair]
            left, right = info["table"][a], info["table"][b]

            def subset(label):
                return [q for q in tables[label] if q.get("panel", q.get("split", "")[:2]) == panel
                        and q["left"] == a and q["right"] == b]

            series = subset("timeline")
            require(len(series) == 21, "incorrect checkpoint count")
            total = Fraction(0)
            for j, row in enumerate(series):
                require(int(row["paid_until"]) == 2000*j and
                        sum(int(row[q]) for q in ("positive", "tied", "negative")) == n, "incomplete split signs")
                close(float(row["mean"]), left["macro"][j]-right["macro"][j])
                close(float(row["mean"]), float(Fraction(row["fraction"])))
                total += Fraction(row["fraction"])*(1 if j in (0, 20) else 2)/40
            close(float(total), left["auc"]["mean"]-right["auc"]["mean"])
            close(float(total), analysis["early"]+analysis["late"])
            if "peer" in check:
                latest = max(int(r["paid_until"]) for r in series if int(r["recipients_with_recycled_actions"]) == 0)
                require(latest == analysis["before_recycling"]["at"]
                        and latest <= 40000-check["peer"]["longest_tail"] < latest+2000, "recycling boundary")
            for j, record in enumerate(subset("buckets")):
                require(int(record["bucket"]) == j+1, "bucket labels changed")
                attempts = int(record["attempts"])
                won, lost, both, neither = (int(record[k]) for k in ("gained", "lost", "both_land", "neither"))
                require(won+lost+both+neither == attempts, "missing launch pair")
                close((won+both)/attempts, left["by_bucket"][-1][j])
                close((lost+both)/attempts, right["by_bucket"][-1][j])
                close((won-lost)/(5*attempts), float(record["endpoint_contribution"]))
                bucket = analysis["buckets"][j]
                for field in ("draw_gap", "step_gap", "draw_contribution", "length_contribution", "empty_pairs"):
                    close(bucket[field], float(record[field]))
                close(bucket["step_gap"], bucket["draw_contribution"]+bucket["length_contribution"])
                close(bucket["step_gap"], check["step"]["gaps"][j])
                close(bucket["draw_gap"], check["draw"]["gaps"][j])
            group = subset("splits")
            require(len(group) == n, "missing partition")
            for key, metric in (("area", "auc"), ("end", "end"), ("firm", "firm")):
                close(fmean(float(q[key]) for q in group), left[metric]["mean"]-right[metric]["mean"])
            close(fmean(float(q["step_gap_B5"]) for q in group), check["step"]["gaps"][4])
            require(sum(int(q["pass"]) for q in group) == check["matched_splits"], "wrong practice count")
            for q in subset("practice"):
                target = check if q["scope"] == "panel" else check["by_split"][q["scope"]]
                require(int(q["pass"]) == target["adequate"], "practice verdict mismatch")
                for kind in ("draw", "step"):
                    for field in ("max_gap", "mean_tv"):
                        close(target[kind][field], float(q[kind+"_"+field]))
    for k, rows in tables.items():
        require(len(rows) == expected[k], "mismatched number of "+k+" rows")
    return dict(expected)


def verify_entries(entries, row, height):
    where = [[], []]
    for f, _, n, _, _, _, d, length, high in entries:
        require(0 <= d <= n and not (f == 8 and d > 0), "assigned a stress launch")
        if n == d:
            require(length is None and high is None, "unexpected ascent")
        else:
            require(height-5 <= length < 24 and height+10 <= high <= 40, "impossible entry to a stress row")
            where[0].append(length)
            where[1].append(high)
    require(sum(x[6] for x in entries) == int(row["at_launch"]) and
            sum(x[2]-x[6] for x in entries) == int(row["in_flight"]), "wrong visit counts")
    for group, key in zip(where, ("min_prefix", "min_peak"), strict=True):
        require(row[key] == (str(min(group)) if group else ""), "wrong minimum on observed trajectories")


def check_extras(timer, data, atlas):
    """Reconcile the optional update and timing evidence with the downloadable figures."""
    from math import fsum
    from statistics import median
    if data.get("attribution"):
        margins = dict_by(read_table("margins"), lambda x: (*identity(x), int(x["h"])))
        updates = {}
        count = 0
        for r in read_table("updates"):
            key = (*identity(r), int(r["h"]))
            fields = ("actual_fuel", "action", "attempts", "last_step")
            updates.setdefault(key, []).append([*[int(r[k]) for k in fields], float(r["weight"]),
                                               float(r["contribution"]), int(r["at_launch"]),
                                               *[int(r[k]) if r[k] else None for k in ("min_prefix", "min_peak")]])
            count += 1
        require(len(margins) == data["attribution"]["cases"] == 960 and
                count == data["attribution"]["components"], "unexpected attribution coverage")
        for split, rows in atlas["SC"]["roster"].items():
            timer.between()
            for m in rows["support"]:
                for i, seed in enumerate(rows["seeds"]):
                    for j in range(2):
                        key = split, seed, m, j+14
                        q, census = rows["support"][m][i][j]
                        own, shared, entries = rows["contributions"][m][i][j]
                        row = margins.pop(key)
                        require(updates.pop(key, []) == entries and [e[:3] for e in entries] == census,
                                "different assignment of updates to reserves")
                        verify_entries(entries, row, j+14)
                        if q is None:
                            require(not entries and own is None and shared is None and not row["gap"],
                                    "empty row has evidence")
                            continue
                        values = [0., 0., 0.]
                        for a in range(3):
                            touched = [v for v in entries if v[1] == a]
                            values[a] = fsum(v[5] for v in touched)
                            require(abs(values[a]-q[a]) <= 2e-12, "Q deposits do not balance")
                            weight = fsum(v[4] for v in touched)
                            require(abs(weight-1+.82**sum(v[2] for v in touched)) <= 2e-12,
                                    "update mass mismatch")
                        top = max(range(3), key=q.__getitem__)
                        runner = max((a for a in range(3) if a != top), key=q.__getitem__)
                        require(int(row["chosen"]) == top and int(row["runner_up"]) == runner, "wrong order")
                        close(q[top]-q[runner], float(row["gap"]))
                        direct = fsum(v[5]*((v[1] == top)-(v[1] == runner)) for v in entries if v[0] == 8)
                        close(direct, own)
                        close(own, float(row["from_fuel_8"]))
                        close(shared, float(row["from_other_levels"]))
                        require(abs(direct+shared-q[top]+q[runner]) <= 2e-12, "incorrect margin")
        require(not updates and not margins, "unassigned evidence")
        print("Update ledger", count, "deposits matched", flush=True)
    if data.get("history"):
        events = data["history"]
        history = dict_by(read_table("history"), lambda r: (*identity(r), r["phase"]))
        require(len(history) == 288, "unexpected history sample")
        total = 0
        for m in ("live", "joint"):
            for phase, counts in events["totals"][m].items():
                lines = [v for k, v in history.items() if k[2:] == (m, phase)]
                require(len(lines) == 72, "history phase incomplete")
                for key, val in counts.items():
                    require(sum(int(r[key]) for r in lines) == val, "aggregate history changed")
                total += counts["draws"]
                for row in lines:
                    ids = atlas["SH"]["roster"][row["split"]]["seeds"][:2]
                    require({int(row["seed"]), int(row["partner"])} == set(ids), "not the registered pair")
                    require(int(row["different"])-int(row["different_unweighted"]) ==
                            int(row["introduced"])-int(row["removed"]), "altered menu totals")
            original = data["panels"]["SH"]["lessons"]["arms"][m]["examples"]
            for key, sample in events["examples"][m].items():
                base = original[key]
                require(base["t"] == sample["paid"] >= sample["through"] and
                        base["index"] == sample["selected"], "future history or changed selection")
                require([i["index"] for i in base["menu"]] == [r[0] for r in sample["menu"]],
                        "order of alternatives changed")
                require(min(sample["menu"], key=lambda x: x[1])[0] == sample["alternate"],
                        "unexpected choice using partner history")
        require(total == events["decisions"], "wrong decision count")
        print("History evidence", total, "original decisions in 144 training runs", flush=True)
    if data.get("speed"):
        timers = {}
        for r in read_table("speed"):
            key = identity(r)
            timers.setdefault(key, []).append((r["implementation"], float(r["teacher_seconds"]),
                                               float(r["training_seconds"])))
        require(len(timers) == 72, "different timing sample")
        for arm, stats in data["speed"]["metrics"].items():
            examples = [values for key, values in timers.items() if key[-1] == arm]
            require(len(examples) == 36, "incomplete timing comparisons")
            for col, label in [(1, "teacher"), (2, "training")]:
                ratios = []
                for t in examples:
                    require(len(t) == 4 and t[0][0] == t[3][0] != t[2][0] == t[1][0], "order changed")
                    ratios.append(1-sum(s[col] for s in t if s[0] == "shortest")/
                                  sum(s[col] for s in t if s[0] == "duration"))
                require(sum(v > 0 for v in ratios) == stats[label]["faster"], "time signs wrong")
                close(median(ratios), stats[label]["median_saving"])
        print("Matched timing and repetition order across all 72 units", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=8)
    a = p.parse_args()
    timer = SeriesBudget(a.minutes, ROOT, allow_acceptance=True)
    print(sys.executable, sys.version.split()[0], "local synthetic, saved observations only", flush=True)
    with exclusive(ROOT):
        timer.between()
        data, atlas = publication(timer)
        counts = replay(timer, data, atlas)
        check_extras(timer, data, atlas)
        counts["discordant_pairs"] = footprints(timer, data, atlas)
        print("Checked viewer", dict(counts), flush=True)
        print("Matched tables", diagnostics(timer, data), "peak", working_set_peak(), flush=True)


if __name__ == "__main__":
    main()
