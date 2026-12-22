"""Generate both public confirmation tables from the same archived report."""
import os
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from autocurriculum.codec import ROOT, atomic, read_json

START = "<!-- split-measured-begin -->"
STOP = "<!-- split-measured-end -->"
NAMES = {
    "original":("Uniform · original bins","按桶均匀 · 原分箱"),
    "uniform":("Uniform · partial","按桶均匀 · 部分共享"),
    "adaptive":("Adaptive 031","自适应 031"),
    "static":("No feedback","关闭反馈"),
    "progress":("Learning progress","学习进展"),
    "fixed":("Fixed stages","固定课程"),
    "rolling":("Rolling","滚动升降"),
}


def signed(x,digits):
    return f"{x:+.{digits}f}".replace("-","−")


def interval(r,kind,main):
    k = "adjusted_" if main else ""
    d,m = (5,1) if kind=="auc" else (2,100)
    v,a,b = [signed(r[z]*m,d) for z in ("mean",k+"low",k+"high")]
    return f"{v} [{a}, {b}]"


def render(data,zh=False):
    def t(en,cn):
        return cn if zh else en
    def name(m):
        return t(*NAMES[m])
    table,comp = data["table"],data["comparisons"]
    def win(contrast):
        return all(comp[contrast][metric]["verdict"]=="gain" for metric in ("auc","end"))
    if win("uniform-original") and win("adaptive-uniform"):
        headline=t("Partial fuel sharing improved both learning area and final success. With that representation fixed, teacher 031 improved both again over uniform sampling.",
                   "部分共享分箱稳定提高了学习曲线面积和末值。在相同分箱下，自适应教师 031 的两项指标又都稳定超过按桶均匀。")
    elif win("uniform-original"):
        headline=t("Partial fuel sharing passed both stability tests. Teacher 031 did not establish a stable advantage on both endpoints over uniform.",
                   "部分共享分箱通过两项稳定性检验。教师 031 相对按桶均匀的两项指标未同时达到标准。")
    elif win("adaptive-uniform"):
        headline=t("Teacher 031 improved both endpoints over uniform with the same student. The benefit of partial sharing remains uncertain on at least one endpoint.",
                   "在相同分箱下，教师 031 的两项指标均稳定超过按桶均匀。部分共享分箱至少有一项收益尚不确定。")
    else:
        headline=t("Neither primary comparison established a stable gain for both endpoints.",
                   "两组主比较都未能同时确立面积和末值的稳定提升。")
    paragraphs=["**"+headline+"**","",t(
        "The confirmation study uses 16 new starting partitions with eight paired training seeds each. Each of the seven methods trains 128 students for 40,000 interactions each. Every row except the original reference uses partial sharing. The 355 held-out starts in each split are scored greedily at 21 checkpoints. Training success includes exploration.",
        "正式验证使用 16 组新起点拆分，每组 8 个配对种子。七种方法各训练 128 名学生，每人 40,000 步。除原分箱对照外，所有方法都用部分共享。每组有 355 个封存起点，在 21 个检查点做贪心试飞。训练内成功率包含探索。"),"",
        t("|Teacher|Area|End %|B5 %|Worst %|Drop, pp|High %|Train %|",
          "|教师|面积|末值 %|B5 %|最差桶 %|遗忘百分点|高空 %|训练内 %|"),
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for m in NAMES:
        g=table[m]
        def entry(k,scale=100,d=2,sd=False):
            val=f"{g[k]['mean']*scale:.{d}f}"
            if sd:
                val+=f" ± {g[k]['sd']*scale:.{d}f}"
            return val
        paragraphs.append("|"+"|".join([name(m),entry("auc",1,5,True),entry("end",sd=True),
                                         *[entry(k) for k in ("b5","worst","forget","shift","train_success")]])+"|")
    best_area,best_end,most_drop=[name(max(table,key=lambda m:table[m][k]["mean"])) for k in ("auc","end","forget")]
    paragraphs+=["",t(
        f"The largest area was for **{best_area}**, highest end success for **{best_end}** and largest mean drop for **{most_drop}**. These are descriptive ranks. The ± values are sample standard deviations of split means. Drop averages each bucket's peak-to-end decline. High uses the 415 starts at heights 17–20.",
        f"面积均值最高的是**{best_area}**，末值最高的是**{best_end}**，平均遗忘最多的是**{most_drop}**。这些排名只描述样本均值。± 后为拆分均值之间的样本标准差。遗忘指各桶从峰值到末值的平均回落。高空使用高度 17 至 20 的 415 个起点。"),"",
        t("### Prespecified comparisons","### 预先登记的两组比较"),"",
        t("A stable gain needs a positive lower bound in the adjusted 98.75% interval and at least 12 positive splits. The 20,000 bootstrap draws resample whole partitions. A gain on one endpoint does not establish an overall win.",
          "稳定提升要求校正后 98.75% 区间的下界严格大于零，且至少 12 组拆分为正。自助法按完整拆分重采样 20,000 次。两项都通过才判断整体胜出。"),"",
        t("|Difference|Endpoint|Mean and adjusted interval|Positive / tied / negative|Lowest split|Decision|",
          "|差值|指标|均值及校正区间|正 / 平 / 负|最小差值拆分|判断|"),
        "|---|---|---:|---:|---|---|"]
    for pair in ("uniform-original","adaptive-uniform"):
        label=t("Partial − original","部分共享 − 原分箱") if pair=="uniform-original" else t("Adaptive − uniform","自适应 − 按桶均匀")
        for k in ("auc","end"):
            r=comp[pair][k]
            word={"gain":t("Gain","稳定提升"),"loss":t("Loss","稳定下降"),
                  "unresolved":t("Unresolved","尚不能区分")}[r["verdict"]]
            kind=t("Area","面积") if k=="auc" else t("End, pp","末值百分点")
            val=r["splits"][r["worst"]]
            lowest=signed(val,5) if k=="auc" else signed(val*100,2)
            paragraphs.append(f"|{label}|{kind}|{interval(r,k,True)}|{r['positive']} / {r['ties']} / {r['negative']}|{r['worst']} · {lowest}|{word}|")
    feedback = comp["adaptive-static"]
    fixed = comp["adaptive-fixed"]
    a,e=interval(feedback["auc"],"auc",False),interval(feedback["end"],"end",False)
    fa,fe=interval(fixed["auc"],"auc",False),interval(fixed["end"],"end",False)
    dose=table["adaptive"]["share"][4]
    control=table["static"]["share"][4]
    paragraphs+=["",t(
        f"**What feedback added.** Against its own feedback-free schedule, 031 changed area by {a} and end success by {e} percentage points. The two schedules allocated {dose:.1%} and {control:.1%} of starts to B5. This comparison combines real-time adaptation and the resulting shift in average practice frequency.",
        f"**开启反馈的影响。** 031 相对关闭反馈的同一时段安排，面积差为 {a}，末值差为 {e} 个百分点。两组实际分给 B5 的起点占比分别为 {dose:.1%} 和 {control:.1%}。这个对照同时包含实时调整和由此引起的平均练习配比变化。"),"",t(
        f"**Against fixed stages.** The respective gains were {fa} in area and {fe} percentage points at the endpoint. These two additional contrasts use descriptive 95% intervals.",
        f"**相对固定课程。** 面积差为 {fa}，末值差为 {fe} 个百分点。以上两组补充比较都给出描述性的 95% 区间。"),""]
    main=table["adaptive"]
    b=data["failures"]["adaptive"]
    if b["cases"]:
        case=b["cases"][0]
        key="("+", ".join(map(str,case["start"]))+")"
        paragraphs.extend([t(
            f"**One failure mode.** B5 accounts for {b['buckets'][4]} of 031's {b['count']} held-out endpoint misses. The most frequent failed start, `{key}`, failed on {case['misses']} of its {case['trials']} appearances. The higher-start score was {main['shift']['mean']:.2%}. A triple can appear on multiple partitions or along a training path.",
            f"**失败案例。** 031 的 {b['count']} 次封存末值失败中，{b['buckets'][4]} 次发生在 B5。失败次数最多的起点 `{key}` 出现 {case['trials']} 次，其中 {case['misses']} 次失败。高空起步成功率为 {main['shift']['mean']:.2%}。同一起点可能跨拆分重复出现，也可能在训练飞行途中经过。"),""])
    if data.get("misses"):
        records=[r for r in data["misses"] if r["method"]=="adaptive"]
        no,tie,strict=[sum(r["preference"]==status for r in records) for status in ("unvisited","tie","strict")]
        uses=[data["interaction_shares"][m]["share"][4] for m in ("adaptive","uniform")]
        starts=table["uniform"]["share"][4]
        paragraphs+= [t(
            f"**Time spent on B5.** The [draw probabilities](report/multisplit.html?lang=en#allocation) adapt to completed training flights. B5 received {dose:.2%} of starts and {uses[0]:.2%} of steps with 031. Uniform allocated {starts:.2%} of starts and {uses[1]:.2%} of steps.",
            f"**实际预算。** [选题概率](report/multisplit.html#allocation)随训练表现调整。031 把 {dose:.2%} 的起点和 {uses[0]:.2%} 的训练步数分给 B5。按桶均匀分别为 {starts:.2%} 和 {uses[1]:.2%}。"),"",
            t(f"At the first irreversible action, {no} misses had no Q row, {tie} had tied maximizers and {strict} had a unique best action. [Inspect S08](report/multisplit.html?lang=en&error=s08#failures) or read the [retrospective analysis](docs/multisplit-failures.md) and [all four methods' misses](report/split_misses.csv).",
              f"在首次失去软着陆机会的那一步，031 有 {no} 次没有 Q 行，{tie} 次最高分并列，{strict} 次选择了唯一最高分的错误动作。可直接[复盘 S08](report/multisplit.html?error=s08#failures)，查看[事后分析](docs/multisplit-failures.md)及[四组失败明细](report/split_misses.csv)。")]
    return "\n".join(paragraphs).strip()


def matched_block(data,zh):
    def t(en,cn):
        return cn if zh else en
    def name(m):
        if m=="matched":
            return t("Fixed profile","按时段匹配的课表")
        return t(*NAMES[m])
    g=data["balance"]
    title=t("### Does live feedback beat a fixed practice profile?","### 练习份额接近时，实时反馈还有额外优势吗？")
    result={"gain":t("Both measures favor 031.","两项均支持 031 占优。"),
            "loss":t("Both measures favor the profile.","两项均支持时段课表占优。"),
            "unresolved":t("An advantage on both endpoints was not established. This does not show equivalence.",
                           "尚不能判定哪种方法两项都更强，也不能据此宣称等效。")}[data["primary_verdict"]]
    status=t("met","通过") if g["adequate"] else t("missed","未通过")
    block=[title,"",t(
        "A [separate registration](docs/matched-protocol.md) used 16 fresh partitions and five paired seeds each. A fixed timetable follows the mean bucket draws of the 24 earlier 031 development students in each 2,000-step window. Fitting reuses 960,000 historical interactions. Each of the 240 new students gets 40,000 steps.",
        "[补充实验 042](docs/matched-protocol.md)另外预注册了 16 组新拆分，每组 5 对种子。用 031 在开发阶段的 24 份训练记录，按每 2,000 步内各桶选题占比的均值生成固定课表。拟合复用 96 万个历史交互。240 名新学生每人训练 40,000 步。"),"",
        t("|Method|Area|End %|B5 starts %|B5 steps %|Teacher ms|",
          "|方法|面积|末值 %|B5 起点 %|B5 步数 %|教师毫秒|"),"|---|---:|---:|---:|---:|---:|"]
    for m in data["config"]["order"]:
        x=data["table"][m]
        block.append(f"|{name(m)}|{x['auc']['mean']:.5f} ± {x['auc']['sd']:.5f}|"
                     f"{x['end']['mean']*100:.2f} ± {x['end']['sd']*100:.2f}|{x['share'][4]*100:.2f}|"
                     f"{data['interaction_shares'][m]['share'][4]*100:.2f}|{x['teacher_s']['mean']*1000:.1f}|")
    diff=data["comparisons"]["adaptive-matched"]
    area=interval(diff["auc"],"auc",True)
    end="{} [{}, {}]".format(*(signed(100*diff["end"][k],3) for k in ("mean","adjusted_low","adjusted_high")))
    tv=g["mean_tv"]
    gap=g["b5_gap"]*100
    block+=["",t(
        f"The profile {status} the matching criteria. The mean total variation across windows was {tv:.4f} and the B5 draw gap was {gap:.3f} percentage points. Teacher time is the mean per student in this cohort.",
        f"练习份额{status}预设的匹配检查。窗口平均总变差距离为 {tv:.4f}，B5 选题份额相差 {gap:.3f} 个百分点。教师用时是本组每名学生的平均值。"),"",
        t(f"031 minus the fixed profile gave an area difference of {area} and an endpoint difference of {end} percentage points. The adjusted intervals are 97.5% with whole partitions resampled. **{result}**",
          f"031 减去时段课表，面积差 {area}，末值差 {end} 个百分点。两项均按整组重采样，使用 97.5% 校正区间。**{result}**"),"",
        t("[Interactive comparison](report/multisplit.html?lang=en#profile) · [Exposure](report/matched_exposure.csv) · [Paired results](report/matched_effects.csv) · [Reproduction](docs/matched-records.md)",
          "[交互对照](report/multisplit.html#profile) · [时段占比](report/matched_exposure.csv) · [配对结果](report/matched_effects.csv) · [复现步骤](docs/matched-records.md)")]
    return "\n".join(block)


def origin_block(origins, zh):
    n = len(origins["cells"])
    covered = sum(origins["observed"])
    tests = origins["effects"]
    area = tests["adaptive-uniform"]["auc"]
    good, tied, poor = (area[k] for k in ("positive","tied","negative"))
    def t(en, cn):
        return cn if zh else en
    block = [
        t("### Do repeated starts explain the gains?", "### 重复出现的起点能解释提升吗？"), "",
        t(f"The 16 confirmation partitions assessed {covered:,} of {n:,} feasible starts. This post-hoc check averages all paired results at each distinct start. The {n-covered} unassessed starts have no scores. Only the original split means enter the registered tests.",
          f"16 组正式拆分覆盖了 {n:,} 个可解起点中的 {covered:,} 个。事后检查先在每个起点汇总所有配对结果，未覆盖的 {n-covered} 个起点留空。预注册检验仍按原拆分均值计算。"), "",
        t("|Difference|Unique within bucket, area|Final, pp|All unique starts, area|Final, pp|",
          "|配对差|桶内起点同权 · 面积差|末值差 · 点|所有起点同权 · 面积差|末值差 · 点|"),
        "|---|---:|---:|---:|---:|"]
    for pair, title in [("uniform-original", t("Partial minus original", "部分共享 − 原分箱")),
                        ("adaptive-uniform", t("031 minus uniform", "031 − 按桶均匀"))]:
        c = tests[pair]
        block.append("|" + title + "|" + "|".join(
            signed(c[metric][mode]*scale, places) for mode in ("distinct", "flat")
            for metric,scale,places in [("auc",1,5), ("end",100,3)]) + "|")
    block += ["", t(
        f"Relative to uniform, 031 improves area on {good:,} starts, ties on {tied:,} and loses on {poor:,}. The larger gains on B5 outweigh many smaller losses. Try [changing the B5 weight](report/multisplit.html?lang=en#origins), inspect [two neighboring starts](report/multisplit.html?lang=en&origin=15,0,6#atlas) or see the [calculation](docs/origins.md) and [full grid](report/split_origins.csv).",
        f"031 相对按桶均匀，面积在 {good:,} 个起点上升、{tied:,} 个持平、{poor:,} 个下降。B5 较大的收益抵消了许多较小的回落。可以[改变 B5 评测权重](report/multisplit.html#origins)，对照[两个相邻起点](report/multisplit.html?origin=15,0,6#atlas)，或查看[计算方法](docs/origins.md)和[完整起点表](report/split_origins.csv)。")]
    flights = sum(cell["n"] * len(cell["totals"]) for cell in origins["cells"])
    block += ["", t(
        f"The map gives access to all {flights:,} saved final flights. Pick a start, partition and seed, or [replay the 007 example](report/multisplit.html?lang=en&flight=4,1,2&split=S07&contrast=uniform-original#flight). Only the eight preselected starts per partition have the entire timeline.",
        f"起点图可以回放全部 {flights:,} 条封存末次轨迹。选择起点、拆分和种子，或直接[回看 007 的旧案例](report/multisplit.html?flight=4,1,2&split=S07&contrast=uniform-original#flight)。每个拆分预留的八个起点有完整时间轴。")]
    return "\n".join(block)


def cost_block(cost, zh):
    runs = cost["histories"]
    draws = cost["totals"]["lessons"]
    faster, timed = cost["positive"], cost["timed"]
    cut = cost["reduction"]["median"]
    if zh:
        return (
            "### 查看教师如何选题\n\n"
            "运行 `python run.py coach --step 8000`，逐桶查看第 8,000 步所用的训练胜场、平滑成功率、时间权重和抽样概率。"
            "一次飞行跨过切换点时，新的权重从下一次选题生效。\n\n"
            f"[增量计算](autocurriculum/multi/policy_cached.py)在 {runs} 份训练日志的 {draws:,} 次选题中与封存实现完全一致。"
            f"开发日志上有 {faster}/{timed} 份更快，教师循环耗时的配对降幅中位数为 {cut:.1%}。"
            "计时不含学生学习和环境模拟。原研究保留当时的用时。[计时与复核](docs/PERF.md)")
    return (
        "### Inspect a training draw\n\n"
        "Run `python run.py coach --step 8000` to see recent wins, smoothed rates, time weights and draw "
        "probabilities for the lesson covering step 8,000. A new weight takes effect at the next draw "
        "if the clock changes during a flight.\n\n"
        f"[Incremental scoring](autocurriculum/multi/policy_cached.py) matched the frozen teacher on "
        f"all {draws:,} draws from {runs} histories. It was faster on {faster}/{timed} development logs. "
        f"The median paired reduction in teacher-loop time was {cut:.1%}. The timings exclude student "
        "updates and physics. The studies retain their original costs. [Timing and verification](docs/PERF.md)")


def sync(write=False):
    data=read_json(ROOT/"report/multisplit.json")
    mechanism=read_json(ROOT/"report/matched.json")
    cost=read_json(ROOT/"runs/043/summary.json")
    for filename,zh in (("README.md",False),("README.zh-CN.md",True)):
        path=ROOT/filename
        text=path.read_text(encoding="utf-8")
        if text.count(START)!=1 or text.count(STOP)!=1:
            raise ValueError("cross-partition markers missing")
        left,tail=text.split(START)
        _,right=tail.split(STOP)
        new=left+START+"\n"+render(data,zh)+"\n"+STOP+right
        begin,end="<!-- origin-measured-begin -->","<!-- origin-measured-end -->"
        if new.count(begin)!=1 or new.count(end)!=1:
            raise ValueError("origin markers missing")
        left,tail=new.split(begin)
        _,right=tail.split(end)
        new=left+begin+"\n"+origin_block(data["origins"],zh)+"\n"+end+right
        begin,end="<!-- matched-measured-begin -->","<!-- matched-measured-end -->"
        if new.count(begin)!=1 or new.count(end)!=1:
            raise ValueError("matched-study markers missing")
        left,tail=new.split(begin)
        _,right=tail.split(end)
        new=left+begin+"\n"+matched_block(mechanism,zh)+"\n"+end+right
        begin,end="<!-- cost-measured-begin -->","<!-- cost-measured-end -->"
        if new.count(begin)!=1 or new.count(end)!=1:
            raise ValueError("teacher-cost markers missing")
        left,tail=new.split(begin)
        _,right=tail.split(end)
        new=left+begin+"\n"+cost_block(cost,zh)+"\n"+end+right
        if new!=text:
            if not write:
                raise ValueError("outdated split results in "+filename)
            atomic(path,new.encode("utf-8"))
        print(filename,"checked against multisplit.json, matched.json and 043/summary.json")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    sync(p.parse_args().write)
