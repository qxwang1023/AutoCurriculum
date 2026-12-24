"""Human-readable components of the supplementary intervention."""
from fractions import Fraction


def comparisons(view):
    for name, row in view["effects"].items():
        for metric in view["plan"]["metrics"]:
            r = row[metric]
            yield dict(comparison=name, metric=metric,
                       **{k: r[k] for k in ("mean", "sd", "positive", "ties", "negative", "low", "high",
                                             "adjusted_low", "adjusted_high", "before_tail")},
                       common_step=view["last_common"], omit_min=r["leave_out"][0], omit_max=r["leave_out"][1])


def students(rows):
    for m, group in rows.items():
        for r in group:
            opening = r["prefix"]
            yield dict(split=r["split"], seed=r["seed"], method=m, steps=40000, extra_steps=0,
                       prefix_draws=opening["draws"], prefix_paid=opening["paid"], prefix_sha256=opening["history"],
                       q_through_switch=opening["q"], post_area=float(r["post_area"]),
                       **{k: r[k] for k in ("end", "auc", "strict", "tie", "unvisited", "b5", "worst", "forget",
                                             "episodes", "draw_count", "training_s", "teacher_s")})


def links(transfers):
    names = ("donor_draws", "draws", "overlap", "task_tv", "padded", "unused")
    for arm, group in transfers.items():
        for r in group:
            yield dict(method=arm, **{k: r[k] for k in ("split", "seed", "at", "paid_at", "prefix_source",
                                                         "suffix_source", "source_prefix", "source_suffix")},
                       **{k: r["peer"][k] for k in (*names, "common_steps", "tail_steps")},
                       **{"suffix_"+k: r["suffix_match"][k] for k in names})


def effects(records):
    for r in records:
        yield {k: str(v) if isinstance(v, Fraction) else v for k, v in r.items()}


def curves(view):
    for name in view["methods"]:
        table = view["table"][name]
        for j, (mean, buckets) in enumerate(zip(table["macro"], table["by_bucket"], strict=True)):
            yield dict(method=name, step=j*2000, macro=mean,
                       **{f"B{b+1}": v for b, v in enumerate(buckets)})


def exports(view, rows, transfers, individual):
    yield "window_summary", comparisons(view)
    yield "window_students", students(rows)
    yield "window_tapes", links(transfers)
    yield "window_pairs", effects(individual)
    yield "window_curves", curves(view)
