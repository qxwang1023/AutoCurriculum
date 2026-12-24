"""Tidy, deterministic exports. Rates and differences are on the 0–1 scale."""
from ..feedback.metrics import SCALARS
from ..multi.exports import buckets


def overall(view):
    for method in view["config"]["order"]:
        row = view["analysis"]["table"][method]
        first = view["flights"]["first"][method]
        yield dict(method=method, students=row["n"], partitions=36,
                   **{k: row[k]["mean"] for k in (*SCALARS, "shift")},
                   **{k+"_partition_sd": row[k]["sd"] for k in (*SCALARS, "shift")},
                   reached=row["reached"], strict_errors=row["counts"]["strict"],
                   tied_errors=row["counts"]["tie"], unvisited_errors=row["counts"]["unvisited"],
                   avoidable_burns=row["burn"], unique_first_success=view["flights"]["unique"][method],
                   b5_unique_path_success=first["b5_unique_success"]/first["b5"])


def primary(view):
    analysis = view["analysis"]
    for a, b, metric in view["plan"]["primary"]:
        key = a+"-"+b
        row = analysis["effects"][key][metric]
        influence = view["origins"]["tests"][key][metric]
        check = analysis["match"]["cut-clock" if key == "clock-cut" else key]
        columns = ("n", "mean", "sd", "positive", "ties", "negative", "low", "high",
                   "adjusted_low", "adjusted_high", "worst", "best", "pair_positive",
                   "pair_ties", "pair_negative", "verdict")
        yield dict(left=a, right=b, metric=metric, **{k: row[k] for k in columns},
                   exposure=check["adequate"], exposure_required=(key not in ("cut-clock", "clock-cut")),
                   omit_partition_low=row["leave_out"][0], omit_partition_high=row["leave_out"][1],
                   omit_start_low=influence["means"][0], omit_start_high=influence["means"][1],
                   omit_start_min_positive=influence["positive"][0], omit_start_max_positive=influence["positive"][1])


def partitions(view):
    stats = view["analysis"]
    for split in view["config"]["splits"]:
        for method in view["config"]["order"]:
            exact = stats["fractions"][method][split]
            row = stats["by_split"][method][split]
            yield dict(split=split, method=method, **{k: row[k] for k in (*SCALARS, "shift")},
                       **{k+"_fraction": exact[k] for k in ("auc", "end", "strict")})


def students(rows):
    for method, group in rows.items():
        for item in group:
            yield dict(split=item["split"], seed=item["seed"], method=method,
                       steps=40000, extra_steps=0, **{k: item[k] for k in (*SCALARS, "shift")},
                       reached=item["reached"], strict_errors=item["counts"]["strict"],
                       tie_errors=item["counts"]["tie"], unvisited_errors=item["counts"]["unvisited"],
                       avoidable_burns=item["burn"], unique_first_success=item["unique_start_rate"],
                       b5_unique_path_success=item["b5_unique_rate"],
                       **buckets(item["by_bucket"][-1], "end_B"),
                       **buckets(item["draw_share"], "draw_B"), **buckets(item["step_share"], "step_B"),
                       learning_sha256=item["hashes"]["learning"])


def missing(events):
    for e in events:
        h, v, f = e["origin"]
        x, y, z = e["state"]
        yield dict(split=e["split"], seed=e["seed"], method=e["method"], bucket=e["b"]+1,
                   index_zero_based=e["i"], height=h, speed=v, fuel=f,
                   actions=" ".join(e["path"]), first_irreversible=e["first"],
                   height_before=x, speed_before=y, fuel_before=z, action=e["action"],
                   feasible=" ".join(map(str, e["possible"])), mask=e["mask"], kind=e["kind"],
                   burn_instead_of_feasible_coast=int(e["action"] > 0 and 0 in e["possible"]),
                   strict_avoidable_burn=int(e["kind"] == "strict" and e["action"] > 0 and 0 in e["possible"]))


def curves(view):
    for m in view["config"]["order"]:
        row = view["analysis"]["table"][m]
        for j, point in enumerate(row["by_bucket"]):
            yield dict(method=m, step=j*2000, macro=row["macro"][j], forgetting=row["forgetting"][j],
                       **buckets(point, "B"))


def practice(view):
    for method in view["config"]["order"]:
        stats = view["analysis"]["table"][method]
        for j, (draw, step) in enumerate(zip(stats["draw_windows"], stats["step_windows"], strict=True)):
            yield dict(method=method, start=j*2000, stop=(j+1)*2000, **buckets(draw, "draw_B"),
                       **buckets(step, "paid_B"))


def exposure(view):
    data = view["analysis"]
    for group, checks in [("all", data["match"]), *data["by_partition"].items()]:
        for comparison, info in checks.items():
            for unit in ("draw", "step"):
                peer = info.get("peer", {})
                yield dict(partition=group, comparison=comparison, adequate=info["adequate"], unit=unit,
                           mean_tv=info[unit]["mean_tv"], max_gap=info[unit]["max_gap"],
                           **buckets(info[unit]["gaps"], "gap_B"),
                           **{k: peer.get(k) for k in ("overlap", "task_tv", "min_overlap", "max_task_tv",
                                                        "padded", "unused", "padded_runs", "unused_runs")})


def transfers(peers):
    for name, group in peers.items():
        for row in group:
            yield dict(method=name, **{k: row[k] for k in ("split", "seed", "donor", "donor_draws", "draws",
                       "common_steps", "tail_steps", "overlap", "task_tv", "padded", "unused", "source")})


def cues(view):
    for m in view["config"]["order"]:
        counts = view["cues"][m]
        for reason, n in sorted(counts.items()):
            yield dict(method=m, reason=reason, count=n, fraction=n/sum(counts.values()))


def origins(data, methods):
    for (b, h, v, f), group in sorted(data.items()):
        for method in methods:
            n, area, wins, strict = group[method]
            yield dict(bucket=b+1, height=h, speed=v, fuel=f, method=method, attempts=n, wins=wins,
                       strict_errors=strict, area=area/(40*n), end=wins/n, strict=strict/n)


def exclusions(omitted, tests):
    for (bucket, h, v, f), values in sorted(omitted.items()):
        for left, right, field in tests:
            estimate, count = values[f"{left}-{right}_{field}"]
            yield dict(bucket=bucket+1, height=h, speed=v, fuel=f, left=left, right=right,
                       metric=field, mean=estimate, positive=count)


def fuel_map(view):
    from .fit import old_boundary
    for h, v, new in view["config"]["arms"]["cut"]["fuel"]["cuts"]:
        yield dict(height=h, speed=v, old_threshold=old_boundary(h, v), new_threshold=new)


def draw_rows(view):
    event = view["lesson"]
    for k, entry in enumerate(event["menu"]):
        h, v, level = entry.get("row", (None,)*3)
        source = entry.get("source") or {}
        estimates = entry.get("estimates", [])
        yield dict(split=event["split"], seed=event["seed"], step=event["step"], bucket=event["bucket"],
                   menu_order=k+1, task_id=entry["id"], cue=entry["cue"], coast_count=entry["coasts"],
                   cost=entry["cost"], selected=entry["id"] == event["selected"], height=h, speed=v, bin=level,
                   **{f"estimate_{a}": estimates[a] if a < len(estimates) else None for a in range(3)},
                   latest_coast_lesson=source.get("lesson"), latest_coast_step=source.get("step"))


def exports(view, rows, peers, failures, states, omitted):
    from .divergence import export
    from .launches import export as launch_counts
    yield "summary", overall(view)
    yield "primary", primary(view)
    yield "partitions", partitions(view)
    yield "students", students(rows)
    yield "curves", curves(view)
    yield "practice", practice(view)
    yield "exposure", exposure(view)
    yield "transfers", transfers(peers)
    yield "cues", cues(view)
    yield "lesson", draw_rows(view)
    yield "errors", missing(failures)
    yield "origins", origins(states, view["config"]["order"])
    yield "exclude", exclusions(omitted, view["plan"]["primary"])
    yield "boundaries", fuel_map(view)
    yield "launches", launch_counts(view)
    if any(view["flights"]["differences"].values()):
        yield "differences", export(view)
