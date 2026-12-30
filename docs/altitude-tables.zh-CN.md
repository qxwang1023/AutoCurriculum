# 034 的六张表怎样读

[English](altitude-tables.md) · [复算命令和二进制格式](altitude-records.zh-CN.md) · [预先固定的诊断](../configs/altitude-diagnostics.json) · [探索清单](../configs/altitude-exploration.json)

## 先确定分母

`NH` 是 033 的 36 个拆分。`SH` 是另列的旧组。每组有 720 个配对学生位置，二者不相加。每次先固定学生、起点和课表，分别走完六种优先顺序。六次全成才给这个位置记 1。一个位置有两个结果，实时为 `live`，同伴为 `peer`。

| `band` | 高度 | 每人起点 | B1 至 B5 每人分母 | 含义 |
|---|---|---:|---|---|
| `original` | 1–16 | 355 | 107, 89, 71, 53, 35 | 本拆分自己的原留出题 |
| `bridge` | 17–20 | 415 | 79, 120, 96, 72, 48 | 全部可解起点，作为旧研究参照 |
| `high` | 21–24 | 394 | 58, 120, 96, 72, 48 | 本轮全部可解起点 |

同桶内，每个位置等权。每桶占整带五分之一。高空每组的实际位置数为 720 × 394 = 283,680，加权分母为 150,336,000。实时与同伴用同一分母。**原始人数、加权分子和百分数是三种不同的量。** 分母大的列保留整数。请用 Python 整数或同等精度工具读入。部分超过电子表格或 JavaScript 的安全精度。

`report/altitude_index.json` 给出文件长度、摘要和每表数据行数。六个 CSV 使用 ASCII、逗号和 LF 换行。页面下载与仓库文件使用同一组字节。各项百分数都是最后一步舍入到九位小数，恰在中点时取偶。复算请用整数列。正差表示实时较高。`P012` 代表并列时按 0、1、2 的固定次序从允许的候选中取首个动作。

## 查成功率与稳健性

- **`altitude_rates.csv`** 用 `cohort,band,measure,condition,value` 定位。主结果只有 `NH,high,all_six,all` 那一行，`value` 留空。`one_order` 每行只看一种优先序。`live`、`peer` 是加权分子，`delta` 是两者之差。除以 `denominator` 再乘 100 得两率及百分点差。`wins,ties,losses` 按整个拆分的整数差计数。`low,high` 和点估计同分母，`low_pp,high_pp` 已换算成百分点。
- 条件切片中，高度、速度和二者组合先汇集条件内各桶位置，再让五桶等权。燃料与燃料余量切片保留原设计的位置权重，在条件内归一。组合值如 `(21|-4)`。`unavailable` 的 `empty_bucket` 表示等权所需的某桶为空，`empty_condition` 表示该条件无位置。估计、符号或区间留空不代表为零。
- **`altitude_omissions.csv`** 每一行只删一类。有别于查看该类自身的成功率。删整个桶时余下四桶各占四分之一。删坐标时在所有学生中删除同一坐标，再按各桶剩余题数等权。删一个课表互配对 `dyad` 时把所在拆分改为 18 人等权，仍保留该拆分的 1/36。删一个拆分时剩余 35 个等权。`removed_coordinates` 只在按题删除时有意义。删去零个可解起点的燃料值会得到原估计。`other_map_cutoffs` 一次移除旧文件中仅用作其他燃料分箱切点的 18 个坐标。
- **`altitude_coordinates.csv`** 每组每个可解高空题一行，`n` 固定为 720。这里的两臂列都是实际人数。`both`、`live_only`、`peer_only`、`neither` 互斥且穷尽。`both_zero` 是 `neither` 的子集，两臂的十二次飞行全部失败。

可从这张逐题表单独重建高空点估计和第五桶贡献。

```python
from csv import DictReader
from fractions import Fraction
from pathlib import Path

with Path("report/altitude_coordinates.csv").open(encoding="ascii", newline="") as f:
    rows = [r for r in DictReader(f) if r["cohort"] == "NH"]
gaps = []
for j in range(1, 6):
    cells = [r for r in rows if int(r["bucket"]) == j]
    net = sum(int(r["live_only"]) - int(r["peer_only"]) for r in cells)
    gaps.append(Fraction(net, sum(int(r["n"]) for r in cells)))
for value in (sum(gaps)/5, gaps[4]/5, sum(gaps[:4])/4):
    print(float(100*value))
```

最后三个数分别是总差、B5 对总差的贡献、删 B5 后四桶差，单位均为百分点。总差等于第二个数加上第三个数的 4/5。

## 查首次失去机会

页面另列六次飞行中成功几次。每个高度带的 `accounts.arms.live.masks` 与 `accounts.arms.peer.masks` 各有第 0 至 63 行，每行给出位置数和权重。从最低位起，六位依次代表 012、021、102、120、201、210 是否成功。按值为 1 的位数分组。如果 `p[j]` 是恰好成功 j 次的位置加权占比，六序平均成功率等于 `p[6] + sum(j * p[j] for j in range(1, 6)) / 6`。全成率只取 `p[6]`。这个恒等式能区分六序全败和成败随顺序变化两种情况。

- **`altitude_pairs.csv`** 的 `paired` 是配对成败，`launch` 是两臂起点练习暴露的交叉表，斜杠左侧为实时。`n` 是位置数，`weight` 是相应权重和。`*_weight` 是两臂成功或共同零成功的加权分子。每行 `contribution_pp` 用整带分母，分区之内相加回到总差。
- **`altitude_losses.csv`** 按每次失败飞行中首次从可解转为不可解的一步归类。`flights` 是失败飞行次数，`weighted_flights` 乘上相应桶内位置权。若一个位置有 k 序失败，每序分得 60/k 个 `units`。`weighted_units` 再乘位置权。一次失败位置的权重只计算一次。
- 失败质量用**同伴减实时**。`net_units` 除以 `mass_denominator` 再乘 100，即该类对实时成功率优势的百分点贡献。分母为 60 倍整带加权分母。每个 `partition` 单独加回总差。不能把 `tick` 和 `row` 等不同分区合计。两臂均未全成时，失败净差总体为零，但可以落在不同步或不同类型。
- `row` 的 `absent`、`tie`、`unique` 区分未建行、多首选、唯一首选。`practice` 取动作前状态，`exact` 指该臂练习时确实在完全相同的状态选过动作，`alias` 仅共享燃料分箱行，`absent` 连该行也未建立。`initial_practice` 取起点。它们是训练后的描述量。`safe_alternative_in_choice_set` 表示原候选中尚有保住机会的其他动作，不能保证此后按表飞行成功。

同一题另一个问题是六序中最早哪一步已无法全成。`altitude.json` 中进入 `panels.NH.bands.high.timing`。`joint` 逐行给出实时步、同伴步、位置数和权重。0 表示全成，正数取失败各序中的最早步。`opportunity.physical_first` 是从该起点任意合法飞行最早可能失去机会的步数。对比时要区分物理可能、实际观察、各失败序平分三种量。详见[着陆界](altitude-clearance.zh-CN.md)。

## 探索项

`panels.NH.exploration.shared` 只看高空中两臂均未六序全成的位置。`overlap` 是两臂都失败的共同顺序数。0 表示各自都有失败，失败顺序没有交集。6 表示十二次全败。每一行依次为位置数、权重、其中十二次全败的位置数及权重。`prefix` 在所有共同失败顺序中按下列优先级归类，一个位置只归一类。

1. 若至少一个共同顺序到首失动作（含）两边都只遇到空行，记 `empty_prefix`。
2. 否则，若至少一个共同顺序到首失的动作完全相同，记 `same_action`。两边必在同一状态做出同一动作，首失步也相同。
3. 否则，若至少一个共同顺序在两边较早的首失步才首次选出不同动作，记 `boundary_split`。
4. 其余有共同失败顺序的位置记 `early_split`，每个共同顺序均在首失前分叉。没有共同失败顺序记 `disjoint`。

`live_tick`、`peer_tick`、`either_tick` 各取单臂或任一臂所有失败顺序的最早一步。`same_tick` 和 `empty_tick` 则分别在动作完全相同和两边全空行的共同失败顺序中取最早一步，0 表示没有相应顺序。这几张表分开读，较晚出现的共同失效不必同时是两臂最早失效。旧组也有同样的记录。

**`altitude_curves.csv`** 每臂 21 帧，每隔 2,000 步。`all_six` 是六序交集，`any_six` 是并集。`first` 表示第一次在记录帧全成。`gain` 和 `loss` 只比较相邻记录帧。上一帧交集加 `gain` 减 `loss` 等于当前交集。第 0 帧之前的交集按空集算。这些列是加权分子。帧间变化无法由采样点确定。

`panels.NH.exploration.changes` 及独立的 SH 对应项，按同一拆分计算高空减原题、高空减过渡。`bands` 每行依次给两臂全量和两臂 B5 对全量的贡献，共用 `split_denominator`。`against` 对两率、差值、第五桶差的贡献和删第五桶后的差，分别重抽相同的 36 个整拆分索引。两带的题目构成会变化。

`exploration.matched` 则从高度 24 的 98 个起点出发，逐人逐初速度对齐 17 至 24。`fuel` 固定初始燃料，`slack` 固定高于最低油耗的余量。全程使用高度 24 的桶权。`paths` 的 256 行以最低位代表高度 17，最高位代表 24。每一位 1 表示该高度六序全成。某位由 0 转为 1 表示在相邻更高一层恢复全成。两种对齐的分母均为 70,560 个学生与参照题组合，加权后为 9,072,000。

这些探索用于解释范围，均不改变正式判据。运行 `python -S -B tools/altitude_downloads.py` 可核对文件和算术。

## 复查示例路径

同一命令还会逐条核对两组、三个高度带的 `cases`。每臂沿自己的路径读候选动作。非零掩码的第 0、1、2 位依次代表推力 0、1、2，零掩码表示空行，允许所有付得起的动作。每到一处都按指定顺序取第一个可选推力，失误后仍然照走，直到核对终点和结局。对比两条动作串便可定位首次分歧。

随后，[独立路径复核器](../tools/altitude_paths.py) 从软着陆倒推，对每个高度、速度和步数上限，用整数的各位记录所有可成功的燃料开销。按**剩余步数**查最低开销，逐一判断各动作的后继状态，核对第一次失去成功机会的位置。这能检查公开示例内部是否一致。要确认实际学得的表行、训练访问情况或全体学生中首个符合条件的示例，仍须用原种子和封存程序重演。

## 如果同一批题换了出现频率

`python -S -B tools/altitude_downloads.py --mixtures` 从高空逐题表读取整数，NH、SH 分开。输出为精确比例，差值乘 100 得百分点。`design` 为原估计，`uniform` 为 394 题直接等权。每次调整对同一组内两臂、所有学生和六种顺序同时生效。下面两种探索各自只改变一个条件。

- **改变第五桶的比重**。令 $w$ 为 B5 的概率，其他四桶平分余量。设 $A$ 是 `other_four`，$B$ 是 `fifth`。新差为 $(1-w)A+wB$。`fifth_zero` 给出使其为零的比重。`all` 表示全程为零，`None` 表示无法打平。只有落在开区间 $(0,1)$ 内的唯一零点才会在两侧出现相反方向。
- **五桶仍各占两成**。允许每题的出现频率相对原值上下浮动最多 $r$，其中 $0\le r\le1$。例如 $r=1/4$ 允许一题使用原权重的 75% 到 125%。各桶总权重不变。记原差为 $D$。第 $b$ 桶每题的实时减同伴之差为 $d_i$，该桶中位数为 $m_b$，题数为 $n_b$。可以达到的差值范围恰为 $[D-rL,D+rL]$，其中

$$
L=\frac{1}{5}\sum_{b=1}^{5}\frac{1}{n_b}\sum_{i\in b}|d_i-m_b|.
$$

桶内权重变化量相加为零，因此每个 $d_i$ 都可减去相同的 $m_b$。把变化量的绝对值换成允许的上限，就得到界。桶内按 $d_i$ 排序，给较低一半用 $1-r$ 倍权重，较高一半用 $1+r$ 倍，恰好达到上界。交换便达到下界。并列按任何顺序分配，奇数个时正中一题不变。两端间的任意值均可通过混合达到。

`within_slope` 是 $L$，`within_min` 和 `within_max` 给出 $r=1$ 的两端。`within_zero` 是可使差值归零的最小 $r$。原差为零时记 0，在允许范围内仍无法打平则记 `None`。恰为 1 时只能打平。极端权重利用了观察到的差异，说明这些题上的点估计怎样随权重变化。它们不预测未来题库，不给出新的置信区间，也不改变原判据。[精确计算](../tools/altitude_mixtures.py) · [小规模穷举](../tests/test_altitude_mixtures.py)
