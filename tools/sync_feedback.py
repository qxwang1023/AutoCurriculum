"""Generate both language editions of the 081 results from the same file."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BEGIN="<!-- feedback-measured-begin -->"
END="<!-- feedback-measured-end -->"


def block(data,zh):
    def t(c,e):
        return c if zh else e
    names=dict(live=t("实时教师 068","Live 068"),yoked=t("同伴课表","Peer schedule"),
               clock=t("时段课表","Time profile"),legacy=t("时段课表 · 013 分箱","Time profile · 013 bins"),
               cycle=t("轮换练习","Shuffled cycles"),uniform=t("按桶均匀","Uniform buckets"),
               reference=t("031 · 013 分箱","031 · 013 bins"))
    tbl=data["table"]
    def v(name,k):
        return tbl[name][k]["mean"]
    verdict=data["verdict"]
    if not (verdict["feedback"]=="unresolved" and data["effects"]["live-clock"]["end"]["verdict"]=="loss"
            and data["effects"]["clock-legacy"]["end"]["verdict"]=="gain"
            and data["effects"]["legacy-clock"]["strict"]["verdict"]=="unresolved"
            and all(x["adequate"] for x in data["match"].values())):
        raise ValueError("081 interpretation changed")
    rows=[
        t("**实时教师 068 未稳定超过两种固定课表。** 两项练习份额检查都通过了。与同伴课表相比，两项差异都未达标。与时段课表相比，末次成功率更低。固定时段课表搭配 048 分箱的末次成功率最高。",
          "**Live teacher 068 did not reliably outperform both fixed controls.** Both exposure checks passed. Neither difference from the peer schedule cleared the rule. Final success was lower than under the time profile. The time profile with fuel bins 048 had the highest final success."),
        "",
        t("24 组新拆分，每组 8 对种子。每人 40,000 步，教师没有额外探测。± 表示拆分均值的样本标准差。末次、B5、明确误选和遗忘来自封存试飞，训练内成功率包含探索。",
          "There are 24 new partitions and eight paired seeds per partition. Each student trains for 40,000 steps with no extra probes. The ± values are sample standard deviations of partition means. Final, B5, strict errors and drop use held-out starts. Training includes exploration."),
        "",
        t("|方法|学习面积|末次 %|B5 %|明确误选 %|遗忘百分点|训练内 %|","|Method|Area|Final %|B5 %|Strict errors %|Drop, pp|Training %|"),
        "|---|---:|---:|---:|---:|---:|---:|"]
    for name,display in names.items():
        row=tbl[name]
        cells=[display,f"{v(name,'auc'):.5f} ± {row['auc']['sd']:.5f}",
               f"{100*v(name,'end'):.3f} ± {100*row['end']['sd']:.3f}"]
        cells.extend(f"{100*v(name,k):.3f}" for k in ("b5","strict","forget","train_success"))
        rows.append("|"+"|".join(cells)+"|")
    rows.extend(["",t("六项主检验以整组拆分为重采样单位，给出 99.1667% 校正区间。稳定提升要求下界大于零且至少 18 组为正。下降采用反向规则。跨零不能证明等效。明确误选是已训练状态第一次失去软着陆机会时，学生对错误动作给出唯一最高分。以全部试飞为分母，五桶等权。",
                    "The six primary tests resample whole partitions and use 99.1667% adjusted intervals. Stable gains need a positive lower bound and at least 18 positive partitions. Losses use the reverse rule. Crossing zero does not imply equivalence. A strict error is a unique maximum on a trained row at the first unrecoverable move. Rates use all flights with equal bucket weights."),
                 "", t("|差值|指标|均差和校正区间|正 / 平 / 负|判断|",
                       "|Difference|Measure|Mean and adjusted interval|Up / tied / down|Decision|"),
                 "|---|---|---:|---:|---|"])
    for a,b,k in data["plan"]["primary"]:
        x=data["effects"][a+"-"+b][k]
        metric={"auc":t("面积","Area"),"end":t("末次百分点","Final, pp"),"strict":t("误选减少百分点","Fewer errors, pp")}[k]
        label={"gain":t("提升","Gain"),"loss":t("下降","Loss"),"unresolved":t("未确定","Unresolved")}[x["verdict"]]
        def fmt(key):
            return f"{x[key]:+.5f}" if k=="auc" else f"{100*x[key]:+.3f}"
        rows.append(f"|{names[a]} − {names[b]}|{metric}|{fmt('mean')} [{fmt('adjusted_low')}, {fmt('adjusted_high')}]|"
                    f"{x['positive']} / {x['ties']} / {x['negative']}|{label}|")
    peers=data["match"]["yoked"]["peer"]
    old,new=(tbl[m]["counts"]["strict"] for m in ("legacy","clock"))
    rows.extend(["",t(
        f"同伴课表平均照用 {peers['overlap']:.3%} 的共同前缀，具体起点分布的平均总变差为 {peers['task_tv']:.3%}。048 把剩油至少 6 的分箱合并后，时段课表的明确误选从 {old} 次降到 {new} 次，末次成功率的提高通过检验，明确误选率的下降仍未通过。",
        f"The peer schedules shared a mean prefix of {peers['overlap']:.3%} with their donors. Mean total variation over starts was {peers['task_tv']:.3%}. Pooling fuel from 6 upward under 048 reduced the time profile's raw strict error count from {old} to {new}. Final success improved reliably. The strict error rate did not clear the rule.")])
    return "\n".join(rows)


def sync(write=False):
    data=json.loads((ROOT/"report/feedback.json").read_text(encoding="utf8"))
    for zh in (False,True):
        path=ROOT/("README.zh-CN.md" if zh else "README.md")
        text=path.read_text(encoding="utf8")
        head,tail=text.split(BEGIN)
        _,tail=tail.split(END)
        expected=head+BEGIN+"\n"+block(data,zh)+"\n"+END+tail
        if text!=expected:
            if not write:
                raise ValueError("081 numbers out of date in "+path.name)
            tmp=path.with_suffix(".tmp")
            tmp.write_text(expected,encoding="utf8",newline="\n")
            tmp.replace(path)
        print(path.name,"verified against feedback.json")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    sync(p.parse_args().write)
