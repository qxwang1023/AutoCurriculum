"""Keep the bilingual LH tables and launch links tied to their actual saved observations."""
import os
from time import monotonic

start = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.atlas import restore
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import hash_file, read_json
from autocurriculum.feedback.files import checked
from autocurriculum.feedback.report import write_changed
from autocurriculum.runtime import exclusive

START = "<!-- adapt-measured-begin -->"
END = "<!-- adapt-measured-end -->"
ARMS = ("clock", "bridge", "live", "peer", "cut", "joint", "shadow")
NAMES = {
    "clock": ("固定", "Fixed"), "bridge": ("实时 106", "Live 106"),
    "live": ("实时 1023", "Live 1023"), "peer": ("互换 1023", "Peer 1023"),
    "cut": ("固定", "Fixed"), "joint": ("实时 1023", "Live 1023"), "shadow": ("互换 1023", "Peer 1023")
}
FUELS = {m: ("1011" if m in ("cut", "joint", "shadow") else "089") for m in ARMS}
DIRECTIONS = {"gain": ("提升", "Gain"), "loss": ("下降", "Loss"), "unresolved": ("尚不能区分", "Unresolved"),
              "unmatched": ("练习未匹配", "Unmatched")}


def tr(zh, pair):
    return pair[0 if zh else 1]


def arm(name, zh):
    return tr(zh, NAMES[name])+" · "+FUELS[name]


def markdown(headers, rows, left=1):
    def line(values):
        return "|"+"|".join(map(str, values))+"|"
    rules = ["---"]*left+["---:"]*(len(headers)-left)
    return "\n".join([line(headers), line(rules), *map(line, rows)])


def measured(view, zh):
    t = view["analysis"]["table"]
    headers = (("教师 · 分箱", "学习面积", "末次 %", "B5 %", "最差桶 %", "遗忘百分点", "明确误选次数") if zh else
               ("Teacher · map", "Area", "End %", "B5 %", "Worst %", "Drop in points", "Strict errors"))
    rows = []
    for m in ARMS:
        v = t[m]
        if v["n"] != 1152:
            raise ValueError("missing LH students")
        rows.append([arm(m, zh), f"{v['auc']['mean']:.6f} ± {v['auc']['sd']:.6f}",
                     f"{100*v['end']['mean']:.4f} ± {100*v['end']['sd']:.4f}",
                     f"{100*v['b5']['mean']:.3f}", f"{100*v['worst']['mean']:.3f}",
                     f"{100*v['forget']['mean']:.3f}", v["counts"]["strict"]])
    return markdown(headers, rows)


def primary(view, zh, full=True):
    headers = (("第一组减去第二组", "指标", "均差和校正区间", "正 / 平 / 负", "判定") if zh else
               ("First minus second", "Metric", "Mean and adjusted interval", "+ / = / −", "Decision"))
    terms = {"auc": ("面积", "Area"), "end": ("末次百分点", "End pp"), "strict": ("明确误选百分点", "Strict error pp")}
    stats = view["analysis"]
    rows = []
    for a, b, m in view["plan"]["primary"]:
        if not full and (a, b) not in (("live", "peer"), ("live", "clock")):
            continue
        key = a+"-"+b
        r = stats["effects"][key][m]
        direction = r["verdict"]
        if key not in ("cut-clock", "clock-cut") and not stats["match"][key]["adequate"]:
            direction = "unmatched"

        def fmt(v):
            return f"{v:+.6f}" if m == "auc" else f"{100*v:+.4f}"

        interval = f"{fmt(r['mean'])} [{fmt(r['adjusted_low'])}, {fmt(r['adjusted_high'])}]"
        tally = f"{r['positive']} / {r['ties']} / {r['negative']}"
        rows.append([arm(a, zh)+" − "+arm(b, zh), tr(zh, terms[m]), interval, tally, tr(zh, DIRECTIONS[direction])])
    return markdown(headers, rows, 2)


def chosen_cases(view):
    cases = view["flights"]["examples"]
    for options in (("live-peer_strict_won", "live-peer_won", "early"),
                    ("live-peer_strict_lost", "live-peer_lost"),
                    ("focus_gain", "focus"), ("braking", "height14"), ("cut-clock_lost",)):
        name = next((k for k in options if k in cases), None)
        if name:
            yield name


def examples(timer, view):
    folder = timer.root/"runs/1042"
    scores = checked(folder/"scores.json", view["hashes"]["scores"])
    reg = checked(timer.root/"runs/1000/manifest.json", view["hashes"]["registration"])
    flights = checked(timer.root/"report/adapt_flights.json", view["exports"]["adapt_flights.json"])
    if flights["source"] != view["hashes"]["scores"] or scores["lock"] != view["hashes"]["lock"]:
        raise ValueError("wrong source evidence")
    examples = []
    for name in chosen_cases(view):
        timer.between()
        c = view["flights"]["examples"][name]
        split, pos, i, frame = (c[k] for k in ("split", "slot", "task", "frame"))
        r = reg["splits"][split]
        pool = checked(timer.root/"runs/1000"/split/"sealed.json", r["files"]["sealed"])
        packet = flights["streams"][split]
        if r["seeds"] != packet["seeds"] or pool[4] != packet["tasks"]:
            raise ValueError("flight references another seed or task")
        seed = r["seeds"][pos]
        j = pos - pos % 2
        key = f"{split}-{r['seeds'][j]}-{r['seeds'][j+1]}"
        saved = checked(folder/"sealed"/(key+".json.gz"), scores["files"][key])
        if saved["lock"] != scores["lock"]:
            raise ValueError("example from a different score lock")
        student = {item["method"]: item for item in saved["results"] if item["seed"] == seed}
        records = restore(packet)[pos]
        evidence = []
        for m in (c["a"], c["b"]):
            result = student[m]
            flag = result["curve"][frame]["bits"][4][i]
            actions = result["b5"][frame][i]
            token = records[flights["order"].index(m)][frame].split()[i]
            if token[1:].split("/")[0] != flag+actions or result["curve"][frame]["step"] != frame*2000:
                raise ValueError("wrong replay checkpoint")
            evidence.append((m, flag == "1", actions))
        wins = [r[1] for r in evidence]
        if ((name.endswith("_won") or name in ("focus_gain", "early")) and wins != [True, False]
                or name.endswith("_lost") and wins != [False, True]
                or name.startswith("focus") and pool[4][i] != [15, -4, 8]
                or name in ("height14", "braking") and pool[4][i] != [14, -4, 8]):
            raise ValueError("example label inconsistent with saved landings")
        examples.append(dict(name=name, split=split, batch=key, seed=seed, step=frame*2000,
                             index=i, start=pool[4][i], evidence=evidence))
    return examples


def case_table(samples, zh, parent=""):
    headers = (("起点与回放", "拆分", "种子", "训练步", "左侧", "右侧") if zh else
               ("Launch and replay", "Partition", "Seed", "Step", "Left", "Right"))
    rows = []
    lang = "" if zh else "&lang=en"
    for e in samples:
        xyz = " / ".join(map(str, e["start"]))
        link = f"[{xyz}]({parent}report/adapt.html?case={e['name']}{lang})"
        names = [arm(m, zh)+" "+tr(zh, ("成功", "landed") if win else ("失败", "missed")) for m, win, _ in e["evidence"]]
        rows.append([link, e["split"], e["seed"], f"{e['step']:,}", *names])
    return markdown(headers, rows, 2)


def window_table(w, zh):
    names = {"live-late": ("1023 后段反馈", "1023 late feedback"), "late-peer": ("早期课表", "Early tape"),
             "live-peer": ("全程反馈", "Full feedback"), "bridge-prior": ("106 后段反馈", "106 late feedback"),
             "difference": ("后段反馈之差", "Difference in late effects")}
    rows = []
    for k, label in names.items():
        values = []
        for metric in w["plan"]["metrics"]:
            r = w["effects"][k][metric]
            unit = 1 if metric == "post_area" else 100
            n = 6 if unit == 1 else 4
            bounds = [f"{unit*r[key]:+.{n}f}" for key in ("mean", "adjusted_low", "adjusted_high")]
            values.append(f"{bounds[0]} [{bounds[1]}, {bounds[2]}]")
        rows.append([tr(zh, label), *values])
    return markdown(("比较", "后段面积和区间", "末次百分点和区间") if zh else
                    ("Contrast", "Late area and interval", "End pp and interval"), rows)


def exposure_table(view, zh):
    stats = view["analysis"]
    rows = []
    for key in ("live-peer", "live-clock", "live-bridge", "joint-shadow", "joint-cut"):
        a, b = key.split("-")
        r = stats["match"][key]
        checks = stats["by_partition"]
        effects = stats["effects"][key]
        passing = {s for s in checks if checks[s][key]["adequate"]}
        both = {s for s in checks if all(effects[m]["splits"][s] > 0 for m in ("auc", "end"))}
        if len(checks) != 36 or any(set(effects[m]["splits"]) != set(checks) for m in ("auc", "end")):
            raise ValueError("incomplete partition exposure census")

        def values(name):
            return " / ".join(f"{100*r[unit][name]:.3f}" for unit in ("draw", "step"))

        rows.append([arm(a, zh)+" − "+arm(b, zh), values("mean_tv"), values("max_gap"),
                     tr(zh, ("通过", "Pass") if r["adequate"] else ("未通过", "Fail")),
                     f"{len(passing)}/36", f"{len(passing & both)}/36"])
    return markdown(("比较", "平均总变差 %", "最大桶差 · 百分点", "总体匹配", "单组匹配", "匹配且两项领先") if zh else
                    ("Comparison", "Mean TV %", "Max gap pp", "Panel match", "Splits matched",
                     "Matched and ahead on both"), rows)


def block(view, samples, w, zh):
    totals = view["totals"]
    if ((totals["students"], totals["steps"], totals["frames"], totals["extra_steps"]) !=
            (8064, 322560000, 169344, 0)
            or view["selection"]["teacher"]["winner"] != "1023"
            or view["selection"]["fuel"]["winner"] != "1011"):
        raise ValueError("different LH design or selection")
    parts = [
        tr(zh, ("每组 1,152 人，36 组拆分各 32 个配对种子。每人 40,000 步，七组共 322,560,000 步，没有额外探测。"
                "± 表示拆分均值的样本标准差。末次与面积按五桶等权计算，遗忘为各桶峰值到末次的平均降幅。",
                "Each arm has 1,152 students across 36 partitions with 32 paired seeds each. There are 40,000 steps "
                "per student and 322,560,000 steps overall, with no extra probes. ± gives the sample SD of partition "
                "means. Endpoint and area weight all buckets equally. Drop averages each bucket’s peak-to-end decline.")),
        measured(view, zh),
        tr(zh, ("互换组照用配对伙伴的实时课表。明确误选指首次使安全着陆变得不可能的动作在当时是唯一首选。"
                "这项诊断只在训练后计算。下表列出原分箱的四项反馈检验。",
                "Each peer follows the partner’s live sequence. Strict errors count a unique best action at the first "
                "irreversible mistake, diagnosed after training. These four tests concern personal feedback with 089.")),
        primary(view, zh, full=False),
        tr(zh, ("每次重采样保留整组拆分。稳定提升要求 99.5833% 校正区间下界为正且至少 27 组领先。"
                "教师对照还要通过练习匹配。下表的数对依次是抽题数和计费步数。判定用总体匹配。"
                "最后两列是描述性计数，分别统计单组匹配和同一组匹配且面积、末次都领先的组数。全部拆分都计入结论。",
                "Resample whole partitions. A stable gain needs a positive lower 99.5833% bound and at least 27 positive "
                "partitions. Teacher comparisons require a panel-wide practice match. Each numeric pair gives draws "
                "then paid steps. The last two counts are descriptive. They count matching splits and splits with "
                "both a match and higher area and endpoint. Every split enters the main comparison.")),
        exposure_table(view, zh),
        tr(zh, ("下列回放取自同一拆分、同一学生种子的成对飞行，举例展示胜负互换。",
                "These flights illustrate individual outcomes at the same launch and student seed.")),
        case_table(samples, zh)
    ]
    if w is not None:
        parts.extend([
            tr(zh, ("补充实验 W 另用 36 个拆分，每组 16 个种子。后段互换保留本人前 8,000 步的完整训练记录，"
                    "从下一道题起用同伴课表。后段面积按剩余 32,000 步归一。以下为 99.5% 区间，单独报告，不改变主判定。",
                    "Supplement W uses a separate 36 partitions with 16 seeds each. A late swap preserves each "
                    "student’s own training through 8,000 steps, then uses the partner’s tape from the next lesson. "
                    "Late area is normalized over the remaining 32,000 steps. Separate 99.5% intervals do not alter LH.")),
            window_table(w, zh)
        ])
    return "\n\n".join(parts)


def update(text, body):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError("missing or duplicate adapt table markers")
    return text.split(START)[0]+START+"\n"+body+"\n"+END+text.split(END)[1]


def run(timer, write):
    root = timer.root
    data = read_json(root/"report/adapt.json")
    samples = examples(timer, data)
    w = None
    if (root/"runs/1051/scores.json").is_file():
        w = checked(root/"report/adapt_window.json", data["exports"]["adapt_window.json"])
        if w["hashes"]["scores"] != hash_file(root/"runs/1051/scores.json"):
            raise ValueError("wrong W evidence")
    pending = {}
    for zh in (False, True):
        timer.between()
        path = root/("README.zh-CN.md" if zh else "README.md")
        original = path.read_text(encoding="utf8")
        text = update(original, block(data, samples, w, zh))
        if original != text:
            pending[path] = text
    if write:
        for path, text in pending.items():
            timer.between()
            write_changed(path, text.encode("utf8"))
    elif pending:
        raise ValueError("outdated bilingual LH evidence")
    print("Matched both README files to LH and", "W" if w else "the original arms",
          "with", len(samples), "flight links each. Updated", len(pending), "documents.", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--minutes", type=float, default=4)
    args = p.parse_args()
    timer = SeriesBudget(args.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        run(timer, args.write)


if __name__ == "__main__":
    main()
