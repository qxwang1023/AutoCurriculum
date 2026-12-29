# 033 导出表怎么读

[English](replication-tables.md) · [离线下载区](../report/replication.html#lang=zh&to=evidence) · [原定方案](replication-protocol.md) · [从原件复核](replication-records.zh-CN.md) · [导出程序](../autocurriculum/replication/tables.py)

网页里可以下载十张 CSV 和[研究摘要 JSON](../report/replication.json)。播放器还可单独导出当前两臂的轨迹。[文件清单](../report/replication_index.json)列出这十张表、摘要和网页的校验值。保留原始 UTF-8 文件。表格软件导入时，把 `priority` 当作文本，避免丢掉 `012` 开头的零。需要复核符号和分数时使用整数程序，防止大数乘积被舍入。

## 只用一张表算区间

下载[拆分表](../report/replication_splits.csv)，在同一目录用 CPython 3.14 运行[这段标准库代码](replication-tables.md#reproduce-the-interval-from-one-download)。它会依次输出实时减同伴的均差、名义 95% 区间的两端以及胜、平、负次数。均差为正表示燃料分箱 089 下实时教师 1127 的加权全成率更高。

计算时严格使用 NH01 到 NH36 的顺序，确认每一行的 `live - peer` 等于 `delta`。每次有放回抽取 36 个完整拆分，整组继承学生、同伴、起点和两个臂，不能把学生单独打散。按[原协议](../configs/replication.json)连续抽 64,000 次，用索引摘要检查随机流。将每次的 36 个差值分子相加，排序后从零起算取第 1,599 和 62,400 项。两项都除以全组分母，再乘以 100 即为百分点。

这段代码只核算给定表格中的数。确认复现还要验证原件、全体匹配通过、区间下界严格大于 0 且至少 27 胜。各拆分的 `matched` 不能代替全体匹配检验。用完整仓库运行 `python -S -B tools/replication_endpoint.py --report` 可以把读到的数与已封存的逐人逐桶计数核对。

## 一个成功有多大权重

同一名学生从同一个起点出发，同一训练臂在同一帧按六种顺序都着陆才记 `J=1`。从该帧起到末帧，每个检查点都满足 `J=1` 才记 `S=1`。分母保留所有末次失败者。因此在第 40,000 步，`J` 和 `S` 必须相同。两帧之间是否一度失败，现有记录无法回答。

令 `L = lcm(107, 89, 71, 53, 35)`。宽度为 `n` 的桶里，每次成功贡献 `L/n` 个整数单位。一名学生的分母为 `5L`，一个拆分为 `100L`，新组全体为 `3600L`。比值乘 100 得百分数，两臂之差乘 100 得百分点。`early` 是 6,000 步，`final` 是 40,000 步。`area_J` 和 `area_S` 按 21 帧算梯形面积，首末帧权重各为 1，中间 19 帧各为 2，分母是相应成功率分母的 40 倍。

例如实时组只在 B5 多成功一次，主差值就增加 `100/(36×20×5×35)` 个百分点。B1 的 107 个起点分摊同样一份桶权重，因此一次成功的贡献更小。直接用净次数除以 255,600 相当于给每个学生与起点的组合相同权重，适合说明实际次数。

## 十张表分别回答什么

|表格|每行表示|读数提示|
|---|---|---|
|[拆分](../report/replication_splits.csv)|36 个 NH 拆分之一|两臂末次总量和差值、早期差、保持面积差、学生胜平负及六项练习统计。`matched` 仅限本拆分。|
|[时间曲线](../report/replication_curves.csv)|一组比较的一个时点或一项面积|每组比较 44 行。面积行的 `steps` 留空。`panel` 区分旧 SH 与新 NH。`other` 标明同伴或固定课表。|
|[学生](../report/replication_students.csv)|一名新学生|共 720 人。`member` 为组内第 1 至 20 人，`dyad` 为第 1 至 10 对，`partner` 为同伴种子。面积用 `area_denominator`，其余比例用 `denominator`。|
|[分桶](../report/replication_buckets.csv)|某组比较的一个桶和一项指标|桶内分母为 `720×width`，算面积再乘 40。五个桶的比例等权平均。|
|[动作顺序](../report/replication_orders.csv)|同一适用范围、时点和比较下的一个顺序|六个固定顺序加 `all_six` 交集。名次等于严格更高的配对差值个数加 1。并列名次相同，交集不排名。|
|[成败事件](../report/replication_events.csv)|一个组内某臂的一类事件|`slots` 为实际位置数，等于 `B1` 至 `B5` 之和。`units/denominator` 给出等桶权重的比例。事件可重叠。|
|[坐标](../report/replication_coordinates.csv)|1,780 个不同物理坐标之一|`copies` 为出现过的拆分数。`live_only` 和 `peer_only` 累计所有副本的末次单臂成功数。`prior` 标记旧 SH 指定的三个坐标。|
|[删减](../report/replication_omissions.csv)|删除整份拆分或整对同伴后的一项指标|36 个拆分与 360 对学生各四行。去掉一份拆分还剩 35 票。去掉一对同伴时该组保留 18 人，仍有 36 票。|
|[练习经历](../report/replication_exposure.csv)|一种分类中的一个组和一种计量单位|每次只读一种分类和单位。`slots` 按实际次数统计，`mass` 使用原整数权重。两臂都成功和两臂都失败也计入总数。|
|[案例](../report/replication_cases.csv)|一个案例、一臂和一个固定顺序|每例 12 行。`bucket` 从 1 起，桶内 `index` 从 0 起。`ticks` 表示飞行步数，`steps` 表示训练步数。|

曲线、分桶与动作顺序表中的 `control` 是 `other` 指定对照的整数分子。`delta_01` 至 `delta_36` 相加等于 `delta`。将单个拆分的差值列除以行分母的三十六分之一，得到该拆分的比例差。列号 01 在两个面板中分别指 SH01 和 NH01，两个面板的学生不一一配对。

## 容易混淆的字段

**每个学生。** `B5` 为末次第五桶成功率，`worst` 为该学生末次表现最差桶的成功率。`decline` 先在每个桶里求自身峰值减末值，再平均五个降幅。`first_three_steps` 是第一次连续三帧加权 `J` 不低于 80% 的起始步数。`unattained` 保留从未达标的人。

**顺序适用范围。** `both` 在空行与最高值并列时都按指定顺序选动作。`empty` 仅改变空行，`tie` 仅改变并列，另一种仍用 012。一次飞行全程固定顺序。每到新状态都要重新查冻结策略。

**成败事件。** `ever` 与 `never` 刚好分完整体。`lost` 表示相邻两帧曾由成功转向失败，一个位置至多计一次。`recovered` 要求丢失后再次成功。`lost_again` 至少丢失两次，即使后来恢复也计入。这里的 `unattained` 是末帧失败，可以分成从未成功 `never`、丢失后从未恢复 `lost_no_recovery`、恢复过但末次失败 `recovered_then_failed`。[摘要 JSON](../report/replication.json) 的 `analysis.timings` 另列各帧的加权转移量，多次丢失会按帧分别统计。

**删去坐标。** `*_contribution` 使用该指标的**原分母**，各坐标的贡献相加正好是全体差值的分子。`*_remaining_delta / *_denominator` 则是删去全部副本、重分各受影响桶内权重后的最简分数。直接减掉原贡献通常得不到这个数。`*_changed_splits` 列出符号变化的拆分，包括从零出发或变成零。所有删减结果都保留在主分析之外。

**练习经历。** `visits` 的斜线前后依次是实时组和同伴组。`exact` 表示曾在该状态执行计费动作，`alias` 表示仅因其他燃料值用过同一 089 表行，`absent` 表示未分配该行。`tape` 区分本人接收的课表需要延长、仅同伴需要延长、两人都不需要。`member_order` 区分每对中提供共享随机流的第一位与第二位。`delta/full_denominator` 给出对主差值的贡献，要求组内比例则用 `total` 作分母。这些分组无法单独确定因果机制。

**轨迹。** `first_from_012` 是同臂相对 012 的首次不同动作，`first_between` 是同序两臂的首次不同动作。`fatal` 是首次选完后再也无法软着陆的推力所在步。飞行从第 1 步计，没有相应事件就留空。`strict` 要求沿途每行都有唯一的已存最高值动作。空行且没有燃料时，虽然只能滑行，也不满足这项更严格的条件。各步状态、掩码、推力与物理上仍可行的动作见 JSON 的 `examples`。
