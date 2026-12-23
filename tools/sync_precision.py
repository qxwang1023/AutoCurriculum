"""Check the Chinese and English Z tables and R teacher evidence from shared data."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import zlib

ROOT = Path(__file__).resolve().parents[1]
BEGIN = "<!-- precision-measured-begin -->"
END = "<!-- precision-measured-end -->"
EXAMPLE_START = "<!-- precision-examples-begin -->"
EXAMPLE_END = "<!-- precision-examples-end -->"


def example_table(data, scene, zh, parent=""):
    """Look up task IDs by coordinates and winners by outcome at that exact ID."""
    split = "Z01"
    seeds = (2232271975, 2324588833)
    order = data["config"]["splits"][split]
    start_names = "高度 / 速度 / 燃料" if zh else "Height / velocity / fuel"
    fixed = "固定组成功次数" if zh else "Fixed landings"
    language = "" if zh else "lang=en&"
    labels = ("同伴胜出", "实时胜出") if zh else ("Peer wins", "Live wins")
    coordinates = [state[1:] for state in scene["starts"]]
    lines = [f"|{start_names}|{seeds[0]}|{seeds[1]}|{fixed}|", "|---|---|---|---:|"]
    for state in ([12, 1, 6], [14, -3, 7]):
        if coordinates.count(state) != 1:
            raise ValueError("missing or duplicated example launch")
        task = coordinates.index(state)
        cells = [f"{state[0]} / {state[1]:+d} / {state[2]}"]
        count = 0
        for seed in seeds:
            student = scene["students"][order.index(seed)]
            live, peer, clock = [student[m]["flags"][20][task] for m in ("live", "yoked", "clock")]
            if {live, peer} != {"0", "1"} or clock not in ("0", "1"):
                raise ValueError("expected opposite outcomes at this start")
            query = f"{language}split={split}&seed={seed}&task={task}&cp=20#starts"
            cells.append(f"[{labels[int(live)]}]({parent}report/precision.html?{query})")
            count += int(clock)
        lines.append("|" + "|".join(cells) + f"|{count}/2|")
    return "\n".join(lines)


def block(data, zh):
    def t(c, e):
        return c if zh else e
    cfg, table, records = data["config"], data["table"], data["records"]
    if (cfg["binding"]["rule"]["id"] != "106" or cfg["binding"]["fuel"]["id"] != "089" or
            records["students"] != 3456 or records["steps"] != 138240000 or records["extra"] != 0 or
            len(cfg["splits"]) != 36 or any(len(seeds)!=32 for seeds in cfg["splits"].values())):
        raise ValueError("different replication design")
    names = dict(live=t("实时 106","Live 106"), yoked=t("同伴课表","Peer schedule"),
                 clock=t("固定 089","Fixed 089"))
    tests = data["plan"]["primary"]
    wins = sum(data["effects"][a+"-"+b][k]["verdict"] == "gain" for a,b,k in tests)
    gates = sum(m["adequate"] for m in data["match"].values())
    rows = [t(f"Z 独立复验保留原教师、分箱、每人 40,000 步和判定门槛。36 组新拆分，每组 32 个配对种子，三种方法共 3,456 名学生。实时组稳定提升 {wins}/4 项，练习份额通过 {gates}/2 项。± 为拆分均值的样本标准差。训练内含探索，其他成功率来自封存起点。",
              f"Z kept the teaching rule, bins, 40,000 steps per student and decision thresholds. Each of 36 new partitions has 32 paired seeds and three methods, giving 3,456 students. Live teaching cleared {wins}/4 gain tests and {gates}/2 exposure checks. The ± values are sample standard deviations of partition means. Training includes exploration. Other success rates use held-out starts."),
            "", t("|方法|学习面积|末次 %|B5 %|最差桶 %|遗忘百分点|训练内 %|高起点 %|",
                  "|Method|Area|Final %|B5 %|Worst %|Drop, pp|Training %|Higher starts %|"),
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for key, label in names.items():
        r = table[key]
        line = [label, f"{r['auc']['mean']:.6f} ± {r['auc']['sd']:.6f}",
                f"{100*r['end']['mean']:.4f} ± {100*r['end']['sd']:.4f}"]
        line.extend(f"{100*r[m]['mean']:.3f}" for m in ("b5","worst","forget","train_success","shift"))
        rows.append("|"+"|".join(line)+"|")
    rows.extend(["", t("学习面积是归一化梯形面积，末次成功率为五桶等权平均。整组重采样 32,000 次。稳定提升要求 99.375% 校正区间下界大于零，且至少 27 组为正。每个对照还需通过练习份额检查。",
                      "Area uses normalized trapezoids. Final success weights the five buckets equally. Resample whole partitions 32,000 times. A stable gain requires a positive lower bound of the 99.375% adjusted interval and at least 27 positive partitions. Each comparison also requires matched practice."),
                 "", t("|实时 106 减去|指标|均差和校正区间|正 / 平 / 负|判断|",
                       "|Live 106 minus|Measure|Mean and adjusted interval|Up / tied / down|Decision|"),
                 "|---|---|---:|---:|---|"])
    for a, b, metric in tests:
        x = data["effects"][a+"-"+b][metric]
        label = t("面积","Area") if metric=="auc" else t("末次百分点","Final, pp")
        values = [x[k] for k in ("mean","adjusted_low","adjusted_high")]
        center, low, high = [(f"{v:+.6f}" if metric=="auc" else f"{100*v:+.4f}") for v in values]
        result = {"gain":t("提升","Gain"), "loss":t("下降","Loss"),
                  "unresolved":t("未确定","Unresolved")}[x["verdict"]]
        rows.append(f"|{names[b]}|{label}|{center} [{low}, {high}]|"
                    f"{x['positive']} / {x['ties']} / {x['negative']}|{result}|")
    peer = data["match"]["yoked"]["peer"]
    paid = data["match"]["clock"]["step"]
    tail = data["tail"]
    gap = tail["groups"]["all"]["delta"][2] * 100
    counts = [sum(x["control"] == m and x["matched"] for x in data["local"]) for m in ("yoked","clock")]
    rows.extend(["", t(
        f"同伴课表与供课者的共同前缀平均占 {peer['overlap']:.3%}，按具体起点的平均总变差为 {peer['task_tv']:.3%}。在任何人重复课表尾段前的最后一个检查点 {tail['checkpoint']:,} 步，实时减同伴为 {gap:+.4f} 个百分点。实时与固定的全程最大桶步数份额差为 {100*paid['max_gap']:.3f} 个百分点。按拆分逐组检查，同伴 {counts[0]}/36、固定 {counts[1]}/36 通过。主分析保留全部拆分。",
        f"The mean donor prefix covered {peer['overlap']:.3%} of the longer schedule. Mean variation by launch was {peer['task_tv']:.3%}. At {tail['checkpoint']:,} steps, the last checkpoint before any tail reuse, live minus peer was {gap:+.4f} pp. The largest full-run step-share gap from fixed was {100*paid['max_gap']:.3f} pp. Local checks passed in {counts[0]}/36 partitions for peer and {counts[1]}/36 for fixed. The primary analysis keeps all partitions.")])
    ties = []
    for key in ("live-yoked", "live-clock"):
        values = data["blocks"][key]["end"]
        ties.append(f"{mean(b['ties'] for b in values[:4]):.2f} → {values[-1]['ties']}")
    rows.extend(["", t(
        f"每个拆分按预定顺序分成四组，每组 8 个配对种子。从四组的平均值到完整样本，末次持平的拆分数分别为同伴 {ties[0]}、固定 {ties[1]}。四组都是完整样本的子集，只有全部 32 个配对种子共同决定结论。",
        f"Mean final tie counts across the four registered eight-seed blocks compared with the full 32 were {ties[0]} for peer and {ties[1]} for fixed. These blocks are nested in the full panel. Only the complete panel determines the result.")])
    sensitivity = data["support"]
    def span(k):
        low, high = sensitivity["contrasts"]["live-"+k]["end"]["vote_range"]
        return f"{low}–{high}"
    focus, mistakes = records["focus"], sensitivity["errors"]["live"]
    if focus["state"] != [15,-4,8] or not focus["attempts"]:
        raise ValueError("unexpected R launch reference")
    at_focus = f"{focus['landings']['live']}/{focus['attempts']}"
    n_strict = table["live"]["counts"]["strict"]
    rows.extend(["", t(
        f"逐一去掉同一起点在全部拆分中的记录并重算桶均值，实时组的末次领先组数相对固定为 {span('clock')}，相对同伴为 {span('yoked')}。这是敏感性检查。主检验不删除起点。实时组有 {n_strict} 次明确误选，其中 {mistakes['burn']} 次本可滑行却消耗了燃料。高度 15、速度 −4、燃料 8 的末次成功次数仅为 {at_focus}。",
        f"Omitting one distinct launch wherever it occurred and recalculating bucket means gave {span('clock')} positive final partitions against fixed and {span('yoked')} against peer. This sensitivity check leaves the primary results unchanged. Of {n_strict} strict live errors, {mistakes['burn']} burned fuel when coasting was viable. Live landed in just {at_focus} final attempts at height 15, velocity −4 and fuel 8.")])
    return "\n".join(rows)


def supplement(choices, cost, zh):
    stats = choices["summary"]
    if stats["pairs"] != 144 or cost["histories"] != 288 or cost["timed"] != 36:
        raise ValueError("missing R histories")
    event = choices["cases"][stats["example"]]
    a, b = event["left"], event["right"]
    if not a or not b or event["mismatch"]:
        raise ValueError("example does not show a shared menu")
    call = f"{event['split']} · {event['pair']}"
    f, n, ms1, ms2 = cost["reduction"]["median"], cost["positive"], cost["reference_ms"], cost["projected_ms"]
    draws = cost["counts"]["draws"]
    if zh:
        decision = "达到预设标准，可供新训练选用" if cost["passed"] else "未达到预设标准，保留原实现"
        return (f"R 的 {stats['pairs']} 对学生中，有 {stats['aligned']} 对在第一次选题分歧时使用相同的时段、桶、初始提议、门控值和候选顺序。"
                f"{call} 的前 {event['prefix']} 题完全相同，第 {event['draw']} 题分别选了 {a['index']} 号和 {b['index']} 号。"
                "这能解释反馈如何改变选题。效果大小由封存对照判断。\n\n"
                f"在相同的 {draws:,} 次选题上，轻量实现逐次决策与原教师完全一致。"
                f"36 份记录各交替计时六对，授课循环耗时中位数为 {ms1:.2f} 和 {ms2:.2f} 毫秒，配对降幅中位数 {f:.2%}，{n}/36 份更快。"
                f"{decision}。计时只覆盖本机授课循环，原实验仍使用原实现。")
    decision = ("It met the criteria for optional use in new training." if cost["passed"] else
                "It missed the gate. Keep the original implementation.")
    return (f"In {stats['aligned']} of {stats['pairs']} R pairs, the first unequal lesson had the same window, bucket, initial proposal, gate and ordered menu. "
            f"For {call} the first {event['prefix']} lessons matched. On draw {event['draw']} the students received IDs {a['index']} and {b['index']}. "
            "This illustrates feedback. Held-out comparisons measure its effect.\n\n"
            f"The lighter rule reproduced all {draws:,} decisions. With six alternating pairs on each of 36 histories, "
            f"median teaching times were {ms1:.2f} and {ms2:.2f} ms. The median paired reduction was {f:.2%}, with {n}/36 histories faster. "
            f"{decision} The timings cover only the local teacher loop. All original experiments retain their original implementation.")


def sync(write=False):
    def read(file):
        return json.loads((ROOT/file).read_text(encoding="utf8"))
    data, choices, cost = [read(k) for k in ("report/precision.json","report/choices.json","runs/124/summary.json")]
    archive = (ROOT/"report/precision_outcomes.json").read_bytes()
    if sha256(archive).hexdigest() != data["exports"]["precision_outcomes.json"]:
        raise ValueError("changed outcome archive")
    archive = json.loads(archive)
    if archive["source"] != data["hashes"]["scores"]:
        raise ValueError("different score index")
    scene = json.loads(zlib.decompress(base64.b64decode(archive["streams"]["Z01"])))
    for name, zh in (("README.zh-CN.md", True), ("README.md", False),
                     ("docs/precision-findings.md", False)):
        path = ROOT/name
        text = path.read_text(encoding="utf8")
        intro, tail = text.split(EXAMPLE_START)
        _, tail = tail.split(EXAMPLE_END)
        table = example_table(data, scene, zh, "../" if path.parent != ROOT else "")
        expected = intro + EXAMPLE_START + "\n" + table + "\n" + EXAMPLE_END + tail
        if path.parent == ROOT:
            prefix, rest = expected.split(BEGIN)
            _, suffix = rest.split(END)
            title = "### 反馈改变了哪道题？" if zh else "### Which lesson changed?"
            parts = [block(data,zh),title,supplement(choices,cost,zh)]
            expected = prefix+BEGIN+"\n"+"\n\n".join(parts)+"\n"+END+suffix
        if text != expected:
            if not write:
                raise ValueError("Z numbers out of date in "+path.name)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(expected,encoding="utf8",newline="\n")
            tmp.replace(path)
        print(path.name, "checked against saved launch outcomes and measurements")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    sync(parser.parse_args().write)
