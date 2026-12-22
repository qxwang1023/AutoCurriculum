"""Generate and check both language versions of the measured results."""
import argparse
import json
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
BEGIN, END = "<!-- measured-begin -->", "<!-- measured-end -->"
LABELS = {
    "uniform": ("Uniform buckets", "按桶均匀"),
    "fixed": ("Fixed", "固定课程"),
    "rolling": ("Rolling", "滚动升降"),
    "progress": ("Progress", "学习进展"),
    "preview": ("Rolling + preview", "滚动加预习"),
    "deficit": ("Progress + errors", "进展加失败率"),
    "positive": ("Gain only", "只看进步"),
    "middle": ("Mid-range", "成功率中段"),
    "no_review": ("No uniform review", "去掉均匀复习"),
    "task": ("Uniform tasks", "按任务均匀")
}


def read(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))


def delta(metric, scale=1, digits=4):
    def fmt(value):
        return f"{value*scale:+.{digits}f}".replace("-", "−")
    return f"{fmt(metric['mean'])} [{fmt(metric['low'])}, {fmt(metric['high'])}]"


def measured(chinese=False):
    def t(en, zh):
        return zh if chinese else en
    results = read("report/summary.json")
    diag = read("report/diagnostics.json")
    main, alt = results["main"], results["alternate"]
    table = main["table"]
    seeds, budget = len(main["config"]["seeds"]), main["config"]["steps"]
    n = sum(main["counts"]["sealed"])
    best_auc = max(table, key=lambda m:table[m]["auc"]["mean"])
    best_end = max(table, key=lambda m:table[m]["end"]["mean"])
    worst_loss = max(table, key=lambda m:table[m]["forget"]["mean"])
    name = lambda m: LABELS[m][int(chinese)]
    lines = [
        t(f"Each of {seeds} paired seeds trained a separate student per teacher for {budget:,} interactions. Training includes exploratory actions. The other columns use {n} held-out starts and equal bucket weights. Values after ± are sample standard deviations across seeds.",
          f"每位教师使用 {seeds} 个配对种子，每名学生训练 {budget:,} 步。训练内成功率包含探索动作，其余各列使用 {n} 个封存起点，五桶等权。± 后为训练种子间样本标准差。"),
        "",
        t("|Teacher|Train %|Area|End %|B5 %|Worst %|Drop, pp|To 80%|",
          "|教师|训练内 %|曲线面积|末值 %|B5 %|最差桶 %|遗忘百分点|达标步数|"),
        "|---|---:|---:|---:|---:|---:|---:|---:|"
    ]
    for key in main["methods"]:
        row = table[key]
        mean = lambda k:row[k]["mean"]
        auc = f"{mean('auc'):.4f} ± {row['auc']['sd']:.4f}"
        end = f"{100*mean('end'):.2f} ± {100*row['end']['sd']:.2f}"
        if key == best_auc:
            auc = "**"+auc+"**"
        if key == best_end:
            end = "**"+end+"**"
        lines.append(f"|{name(key)}|{100*mean('train_success'):.2f}|{auc}|{end}|"
                     f"{100*mean('b5'):.2f}|{100*mean('worst'):.2f}|{100*mean('forget'):.2f}|{mean('restricted_steps'):,.0f}|")
    pu, pf = (main["comparisons"][k] for k in ("progress-uniform", "progress-fixed"))
    repair = main["comparisons"]["preview-rolling"]
    t0, t1 = (fmean(table[m]["first_b5"]) for m in ("rolling","preview"))
    count = sum(row["reached"] for row in table.values())
    total_blocks = sum(row["pre"]["n"] for row in main["shock"].values())
    p = lambda v: delta(v,100,2)
    ca, cb = alt["table"]["uniform"], results["sensitivity"]["uniform"]
    stress = diag["stress"]["summary"]["012"]
    first, second, target = diag["original"], diag["partial"], diag["target"]
    left, right = first["won"], second["won"]
    state = ", ".join(map(str,target["state"]))
    shock_losses = sum(s["declined"] for s in main["shock"].values())
    effect = results["breakdown"][main["number"]]["progress-uniform"]
    share = sum(effect["buckets"][3:]) / sum(effect["buckets"])
    influence = [f"{effect[k]:+.4f}".replace("-", "−") for k in ("low","high")]
    change = results["sensitivity"]["uniform"]["shift"]
    exposure = table["uniform"]["overlap"]["mean"]
    shifted = table["uniform"]["shift"]["mean"]
    lines += [
        "",
        t(f"**{name(best_auc)}** had the largest mean area. **{name(best_end)}** had the highest end mean. **{name(worst_loss)}** showed the largest mean peak-to-end bucket drop. These are descriptive ranks. All {count} main students reached the goal.",
          f"**{name(best_auc)}** 平均面积最高，**{name(best_end)}** 末值均值最高，**{name(worst_loss)}** 平均遗忘最多。排名只描述样本均值。主实验 {count} 名学生均达标。"),
        "",
        t("The primary comparison uses paired 95% bootstrap intervals. End differences are in percentage points.",
          "主比较按训练种子配对，方括号内为 95% 自助法区间，末值差以百分点计。"),
        "",
        t("|Difference|Area|End, pp|","|差值|曲线面积|末值百分点|"),
        "|---|---:|---:|",
        f"|{name('progress')} − {name('uniform')}|{delta(pu['auc'])}|{p(pu['end'])}|",
        f"|{name('progress')} − {name('fixed')}|{delta(pf['auc'])}|{p(pf['end'])}|",
        f"|{name('preview')} − {name('rolling')}|{delta(repair['auc'])}|{p(repair['end'])}|",
        "",
        t(f"**Exploratory breakdown.** Progress had higher area than bucket-uniform on {pu['auc']['wins']} of {seeds} seeds. Leaving out one pair at a time gave means from {influence[0]} to {influence[1]}. B4 and B5 accounted for {share:.1%} of the overall area gap under equal weighting. This describes where the gap appeared. All pairs remain in the study.",
          f"**补充分析。** 学习进展在 {pu['auc']['wins']}/{seeds} 对种子上面积高于按桶均匀。每次暂时去掉一对，其余种子的平均面积差在 {influence[0]} 到 {influence[1]} 之间。五桶等权下，B4 和 B5 合计占总差距的 {share:.1%}。这项分解只描述差距分布，正式结果保留全部配对。"),
        "",
        t(f"Rolling first sampled the fuel-tight bucket at step {t0:,.0f} on average. A 20% preview mixture moved that to {t1:,.0f} and improved area on {repair['auc']['wins']}/{seeds} seeds. Its end advantage remains unresolved.",
          f"滚动教师平均到第 {t0:,.0f} 步才首次抽到燃料最紧的 B5。加入 20% 均匀预习后，平均提前到第 {t1:,.0f} 步，{repair['auc']['wins']}/{seeds} 个种子的面积提高，末值差仍无法区分。"),
        "",
        t(f"**Representation sensitivity.** With partial pooling, uniform sampling reached area {ca['auc']['mean']:.4f} and end success {ca['end']['mean']:.2%}. The paired area change was {delta(cb['auc'])}. On the most frequently failed original start `({state})`, the four core teachers pooled across seeds went from {left}/{first['n']} to {right}/{second['n']} successful landings.",
          f"**表征敏感性。** 部分共享后，按桶均匀的面积为 {ca['auc']['mean']:.4f}，末值为 {ca['end']['mean']:.2%}。面积配对差为 {delta(cb['auc'])}。原分箱失败最多的起点 `({state})`，四位主教师合计从 {left}/{first['n']} 次成功变为 {right}/{second['n']} 次。"),
        "",
        t(f"**Higher launches.** In the bucket-uniform group, an average of {exposure:.1f} of the {n} held-out triples appeared as intermediate training states. At heights 17–20, success dropped to {shifted:.2%}. Partial sharing scored {ca['shift']['mean']:.2%} on those launches, a paired change of {p(change)} percentage points.",
          f"**高空起步。** 按桶均匀组的 {n} 个封存起点中，平均有 {exposure:.1f} 个三元组曾作为训练中间状态出现。起始高度升到 17–20 时，成功率降至 {shifted:.2%}。部分共享在这些高空起点上为 {ca['shift']['mean']:.2%}，配对差为 {p(change)} 个百分点。"),
        "",
        t(f"**Intervention.** Immediate B1 declines occurred in {shock_losses}/{total_blocks} matched hard blocks. In a separate exploratory check on development probes, pooling all fuel levels ≥2 produced {stress['declines']}/{stress['students']} declines, a mean drop of {100*stress['mean_drop']:.2f} points, and {stress['students']-stress['confirmed']} unconfirmed recoveries by step 6,000 after release.",
          f"**干预。** 正式强制练习后 B1 成功率即时下降的有 {shock_losses}/{total_blocks} 人。另做的开发集探索将燃料 ≥2 全部合并，{stress['declines']}/{stress['students']} 人即时退步，平均下降 {100*stress['mean_drop']:.2f} 个百分点，恢复正常授课 6,000 步后仍有 {stress['students']-stress['confirmed']} 人未连续两次恢复。")
    ]
    return "\n".join(lines)


def sync(write=False):
    for chinese in (False, True):
        path=ROOT/("README.zh-CN.md" if chinese else "README.md")
        text=path.read_text(encoding="utf-8")
        if text.count(BEGIN)!=1 or text.count(END)!=1:
            raise ValueError("missing evidence region in "+path.name)
        start, stop = text.index(BEGIN)+len(BEGIN), text.index(END)
        expected = text[:start] + "\n" + measured(chinese) + "\n" + text[stop:]
        if text!=expected:
            if not write:
                raise ValueError("stale numerical results in "+path.name)
            tmp=path.with_suffix(".tmp")
            tmp.write_text(expected, encoding="utf-8", newline="\n")
            tmp.replace(path)
        print("Evidence matches", path.name)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    sync(p.parse_args().write)
