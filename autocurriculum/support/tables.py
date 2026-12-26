"""Portable CSV tables in proportions with exact identities and explicit units."""
import csv
import io


def table(header, values):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    for row in values:
        if len(row) != len(header):
            raise ValueError("wrong number of columns")
        writer.writerow([int(v) if type(v) is bool else v for v in row])
    return buffer.getvalue().encode("utf-8")


MEMBERS = ["split", "seed", "method", "dyad_first", "completed", "cut_steps", "distinct",
           "explored", "training_wins", "training_rate", "mean_length", "teacher_seconds",
           "training_seconds", "audit_seconds", "area", "end", "firm", "path", "strict", "b5",
           "worst", "forget", "shift", "both", "reached_at"]
MEMBERS += [f"{kind}_share_B{i}" for kind in ("draw", "step") for i in range(1, 6)]
ERRORS = ["split", "seed", "method", "bucket", "h", "v", "f", "at", "before_h", "before_v", "before_f",
          "mask", "kind", "thrust", "still_viable_actions", "logged_path"]
EVIDENCE = ["split", "seed", "method", "h", "v", "f", "mask", "kind", "thrust", "landed",
            "Q0", "Q1", "Q2", "visits", "at_same_fuel", "tried_selected",
            "tried_selected_at_same_fuel", "fuel/action/count"]
PRIMARY = ["panel", "left", "right", "metric", "estimate", "exact_fraction", "sd", "low95", "high95",
           "adjusted_low", "adjusted_high", "confidence", "positive", "ties", "negative", "verdict",
           "practice", "student_positive", "student_ties", "student_negative", "drop_split_low",
           "drop_split_high", "matched_splits", "matched_mean", "without_tail_n", "without_tail_mean",
           "drop_launch_low", "drop_launch_high", "omit_h14", "omit_h15"]
MATCH = ["panel", "left", "right", "scope", "pass", "draw_mean_tv", "draw_max_gap", "step_mean_tv",
         "step_max_gap", "overlap", "task_tv", "padded_draws", "unused_draws", "min_overlap", "max_task_tv"]
TRAJECTORY = ["panel", "method", "paid_until", "macro", "forget"]+[f"B{j}" for j in range(1, 6)]
TRAJECTORY += [f"{k}_B{j}" for k in ("draw", "step") for j in range(1, 6)]


def primary_rows(panels):
    for panel, data in panels.items():
        level = 1-.05/len(data["tests"])
        for left, right, metric in data["tests"]:
            name = left+"-"+right
            result = data["effects"][name][metric]
            check = data["match"].get(name) or data["match"][right+"-"+left]
            fixed = result.get("no_recycling", {})
            deleted = []
            if data["deletion"]:
                info = data["deletion"][name][metric]
                focus = {x["launch"][0]: x["remaining"] for x in info["focus"]}
                deleted = [info[s]["remaining"] for s in ("low", "high")]+[focus.get(h) for h in (14, 15)]
            yield [panel, left, right, metric, result["mean"], result["exact_mean"], result["sd"],
                   result["low"], result["high"], result["adjusted_low"], result["adjusted_high"], level,
                   result["positive"], result["ties"], result["negative"], result["verdict"], check["adequate"],
                   result["pair_positive"], result["pair_ties"], result["pair_negative"], *result["omit_partition"],
                   result["matched"]["n"], result["matched"]["mean"], fixed.get("n"), fixed.get("mean"),
                   *(deleted or [None]*4)]


def match_rows(panels):
    for panel, data in panels.items():
        for pair, overall in data["match"].items():
            for unit, values in [("panel", overall), *overall["by_split"].items()]:
                peer = values.get("peer", {})
                yield [panel, *pair.split("-"), unit, values["adequate"],
                       *(values[k][f] for k in ("draw", "step") for f in ("mean_tv", "max_gap")),
                       *(peer.get(k) for k in ("overlap", "task_tv", "padded", "unused",
                                                "min_overlap", "max_task_tv"))]


def course_rows(panels):
    for panel, data in panels.items():
        for name, arm in data["table"].items():
            for j in range(21):
                practice = (arm["draw_windows"][j-1]+arm["step_windows"][j-1] if j else [None]*10)
                yield [panel, name, 2000*j, arm["macro"][j], arm["forgetting"][j],
                       *arm["by_bucket"][j], *practice]


def artifacts(panels, records):
    def items(attr):
        for collector in records.values():
            yield from getattr(collector, attr)

    launches = []
    for panel, src in records.items():
        for (method, b, state), cell in sorted(src.totals.items()):
            launches.append([panel, method, b+1, *state, cell["n"], cell["wins"], cell["firm"]])
    return {"support_primary.csv": table(PRIMARY, primary_rows(panels)),
            "support_practice.csv": table(MATCH, match_rows(panels)),
            "support_curves.csv": table(TRAJECTORY, course_rows(panels)),
            "support_students.csv": table(MEMBERS, items("members")),
            "support_errors.csv": table(ERRORS, items("errors")),
            "support_evidence.csv": table(EVIDENCE, records["SC"].evidence),
            "support_launches.csv": table(["panel", "method", "bucket", "h", "v", "f",
                                           "n", "successes", "firm_successes"], launches)}
