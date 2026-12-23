"""Generate both language editions of the 121 results from the same file."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BEGIN="<!-- practice-measured-begin -->"
END="<!-- practice-measured-end -->"


def block(data,zh):
    def t(c,e):
        return c if zh else e
    if (data["clock"]!="challenger" or data["config"]["binding"]["rule"]["id"]!="106"
            or data["config"]["binding"]["fuel"]["id"]!="089"):
        raise ValueError("different frozen design")
    table=data["table"]
    names=dict(live=t("实时 106","Live 106"),yoked=t("同伴课表","Peer schedule"),
               challenger=t("固定 089","Fixed 089"),baseline=t("固定 048","Fixed 048"),
               legacy=t("固定 013","Fixed 013"))
    labels=dict(names,clock=names["challenger"])
    tests=data["plan"]["primary"]
    match=sum(x["adequate"] for x in data["match"].values())
    good=sum(data["effects"][a+"-"+b][k]["verdict"]=="gain" for a,b,k in tests[:4])
    rows=[t(f"共 36 组独立拆分，每组 8 对学生，每人 40,000 步。实时反馈的四项检验中有 {good} 项稳定提升，{match} 项练习份额检查通过。± 为拆分均值的样本标准差。训练内包括探索，其余表现来自封存试飞。",
            f"Each of 36 independently drawn partitions uses eight paired students per method and 40,000 steps per student. Live practice cleared {good} of four gain tests and {match} of two exposure checks. The ± values are sample standard deviations of partition means. Training includes exploration. Other performance columns use held-out starts."),
          "",
          t("|方法|学习面积|末次 %|B5 %|最差桶 %|明确误选 %|遗忘百分点|训练内 %|",
            "|Method|Area|Final %|B5 %|Worst %|Strict errors %|Drop, pp|Training %|"),
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for m,name in names.items():
        x=table[m]
        line=[name,f"{x['auc']['mean']:.5f} ± {x['auc']['sd']:.5f}",
              f"{100*x['end']['mean']:.3f} ± {100*x['end']['sd']:.3f}"]
        line.extend(f"{100*x[field]['mean']:.3f}" for field in ("b5","worst","strict","forget","train_success"))
        rows.append("|"+"|".join(line)+"|")
    rows.extend(["",t("每项检验按完整拆分重采样 32,000 次。稳定提升要求 99.375% 校正区间下界大于零且至少 27 组为正。下降采用反向规则。明确误选指第一次失去着陆机会时，已训练行对错误动作给出唯一最高分。以全部封存起点为分母，五桶等权。误选减少用旧分箱减新分箱，其余用表中前者减后者。",
                      "Each test resamples whole partitions 32,000 times. Stable gains need a positive lower limit of the 99.375% adjusted interval and at least 27 positive partitions. Losses reverse that rule. A strict error is a uniquely preferred wrong action in a trained row at the first irreversible step. The denominator covers all held-out starts with equal bucket weights. Error reduction subtracts the newer rate from the older rate."),
                 "",t("|差值|指标|均差和校正区间|正 / 平 / 负|判断|",
                      "|Difference|Measure|Mean and adjusted interval|Up / tied / down|Decision|"),
                 "|---|---|---:|---:|---|"])
    for a,b,k in tests:
        x=data["effects"][a+"-"+b][k]
        metric={"auc":t("面积","Area"),"end":t("末次百分点","Final, pp"),
                "strict":t("误选减少百分点","Fewer strict errors, pp")}[k]
        tag={"gain":t("提升","Gain"),"loss":t("下降","Loss"),"unresolved":t("未确定","Unresolved")}[x["verdict"]]
        def fmt(key):
            return f"{x[key]:+.6f}" if k=="auc" else f"{100*x[key]:+.4f}"
        rows.append(f"|{labels[a]} − {labels[b]}|{metric}|{fmt('mean')} [{fmt('adjusted_low')}, {fmt('adjusted_high')}]|"
                    f"{x['positive']} / {x['ties']} / {x['negative']}|{tag}|")
    partner=data["match"]["yoked"]["peer"]
    fixed=data["match"]["clock"]
    a,b,c=(table[m]["counts"]["strict"] for m in ("legacy","baseline","challenger"))
    local={k:sum(x["matched"] for x in data["sensitivity"]["local"] if x["control"]==k)
           for k in ("yoked","clock")}
    rows.extend(["",t(
        f"同伴课表的共同前缀平均占 {partner['overlap']:.3%}，按具体起点的平均总变差为 {partner['task_tv']:.3%}。实时与固定 089 的全程最大实付步数份额差为 {100*fixed['step']['max_gap']:.3f} 个百分点。把同样的门槛单独用于每个拆分时，同伴有 {local['yoked']}/36 组通过，固定有 {local['clock']}/36 组通过。此项只作补充，保留全部拆分。",
        f"The mean shared prefix with the donor is {partner['overlap']:.3%}. Mean total variation by launch is {partner['task_tv']:.3%}. The largest whole-run step-share gap between live and fixed 089 is {100*fixed['step']['max_gap']:.3f} pp. Applying the same limits within partitions gives {local['yoked']}/36 passes for peer and {local['clock']}/36 for fixed. This descriptive check keeps every partition."),
        "",t(f"固定课表下，013、048、089 的明确误选分别为 {a}、{b}、{c} 次。事件数用于定位失误，显著性由拆分间的配对差判断。",
             f"Under the fixed profile, bins 013, 048 and 089 had {a}, {b} and {c} strict errors respectively. Counts locate failures. Paired partition differences determine the statistical conclusions.")])
    return "\n".join(rows)


def sync(write=False):
    data=json.loads((ROOT/"report/practice.json").read_text(encoding="utf8"))
    for zh in (False,True):
        path=ROOT/("README.zh-CN.md" if zh else "README.md")
        text=path.read_text(encoding="utf8")
        head,tail=text.split(BEGIN)
        _,tail=tail.split(END)
        expected=head+BEGIN+"\n"+block(data,zh)+"\n"+END+tail
        if text!=expected:
            if not write:
                raise ValueError("121 numbers out of date in "+path.name)
            tmp=path.with_suffix(".tmp")
            tmp.write_text(expected,encoding="utf8",newline="\n")
            tmp.replace(path)
        print(path.name,"verified against practice.json")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    sync(p.parse_args().write)
