# 怎样复查 1151 的高空着陆结果

> **完整凭据** · 练习、原题、高空均为 36/36 组。见[实测结果和适用范围](altitude-status.zh-CN.md)。

[怎样读六张表](altitude-tables.zh-CN.md)

[English](altitude-records.md) · [主协议](altitude-protocol.zh-CN.md) · [起点来源](altitude-origins.zh-CN.md) · [033 的 1150 记录](replication-records.zh-CN.md) · [机器可读的判据](../configs/altitude.json)

## 从哪一层开始

在完整仓库的根目录一次执行一条命令。以下 Python 命令只用标准库，参考环境是 64 位 CPython 3.14.6。保留仓库内文件的原始换行。Python 程序会检查项目锁、停止标记、墙钟与资源限额。两条 Git 命令分别列出凭据的提交记录。

~~~sh
python -S -B run.py altitude preflight
python -S -B tools/altitude_binding.py plan
python -S -B tools/altitude_progress.py --json
git log --format=%H -- runs/1151/practice.bin
git log --format=%H -- runs/1151/V01.bin
~~~

[盲态读取工具](../tools/altitude_progress.py)核对原输入清单，从 1150 重新构造练习和原评价块的承诺，再核 1151 的校验链。只计完整文件。应见 `practice_splits=36`、`prior_splits=36`、`high_splits=36`、`next_file=null`，索引和封存指针均已就位。另查[练习凭据](https://github.com/qxwang1023/AutoCurriculum/commit/caa23fd269dc21699cb58f66fdea314569549276)是否先于[首个原题块](https://github.com/qxwang1023/AutoCurriculum/commit/077ddd29e6bd611112691c2a9508961d79e9d0cc)提交。这项读回不能作为高空评分许可，也不能代替重新运行学生。

文件缺口、链接、写入中断和承诺变化都会让这项检查停止。保留原件和中断字节，用 `preflight` 辨明状态再由原写入程序续接。内存进度无独立凭据。练习若无完整凭据要整池重来，原题每六组、高空每四组各保存一整块。

## 核对封存顺序和正式成绩

[全部原题](https://github.com/qxwang1023/AutoCurriculum/commit/37029e3678575ba308ceb2ffd6a453eada81c7e8)提交后，`tools/altitude_binding.py prior` 在这一历史位置通过。随后才计算并提交[九个高空块和索引](https://github.com/qxwang1023/AutoCurriculum/commit/edc2f8dfeb712823cf3230568be47c21c58a764a)，再单独提交[封存指针](https://github.com/qxwang1023/AutoCurriculum/commit/fc65efd2f4f9cdb5176a8472c159a86f1190739f)。在完整检出中先运行 `audit`。已有 H 记录时，`prior` 会按设计拒绝把当前检出当成高空计分前的状态。

```sh
python -S -B tools/altitude_binding.py audit
python -S -B run.py altitude summary
python -S -B tools/altitude_endpoint.py
```

1. `preflight` 检查登记、代码、网格、旧记录、容量和 1151 连续记录。若手中只有部分材料，它可以显示缺口。
2. `summary` 要求 18 份主记录和单独提交的索引指针完整。读取原匹配量和新计数，重算唯一正式结果。加 `--json` 可见整数和重抽摘要。
3. [独立算术](../tools/altitude_endpoint.py)自行解析字节，以分数重构权重，用随机位生成重抽索引，核对每个拆分及最后的主结果。它不调用 1151 的评分或统计实现。没有派生报告时去掉 `--compare-report`。
4. 暂无完整诊断报告。下述 `view`、`render`、`case` 和下载核对需要先重建两份完整诊断。
独立算术可直接运行。需要继续诊断时，从 `python -S -B run.py altitude analyze --panel NH --minutes 435` 的首组开始。19 组内存检查不能续接。

[来源审计](../tools/altitude_binding.py)另需完整 Git 历史。运行 `python -S -B tools/altitude_binding.py audit`，检查登记、实现、程序绑定、计划、练习复核、原题重演、全体高空记录和索引指针之间的提交顺序，比较检出字节与相应提交。单个源码包或浅克隆可能缺少必要提交。版本历史能验证提交先后，不能证明第一次查看结果的时间。

两种程序的 `--json` 输出按规范编码后逐字节一致。去掉行尾换行，SHA-256 为 `7075657f5e28323347c97b144ff28a0bbc0cbc13201b43f24fb7fd749ae4b851`。校验链覆盖 18 份凭据，按顺序拼接的 SHA-256 为 `ccfd74bb38d015331afe416888493c7ef9f16b2751e78946368f95932201bc5b`。

## 1,596 字节里保存了什么

1151 复用 1150 的名单、程序与练习依据。旧记录的原件不作写入。完整运行目录的顺序如下。

| 文件 | 数量 × 每份字节 | 有效内容 |
|---|---:|---|
| `plan.bin` | 1 × 36 | `A151` 和 32 字节程序标识 |
| `practice.bin` | 1 × 36 | `P151` 和对全体练习重演及匹配结果的链校验 |
| `V01.bin` 至 `V06.bin` | 6 × 32 | 按 NH 编号每六个拆分的原练习和原评分校验 |
| `H01.bin` 至 `H09.bin` | 9 × 144 | 每四个拆分的 80 字节计数、32 字节有序轨迹摘要、32 字节链校验 |
| `index.bin` | 1 × 36 | `I151` 和对九个高空块的最终链校验 |

每份 H 文件的前 80 字节按大端无符号 16 位整数解读。前十个数为本块第一个拆分的实时 B1–B5、同伴 B1–B5。随后三个拆分顺序相同。每个数是 20 人内**同人同题六序均成功**的位置数。最大为 20 × 120 = 2,400。全体共 360 个整数，占 720 字节。0 表示完整评价后计数为零。缺文件、桶缺失和未知策略都不能写成零。

下面的短例只演示点估计，先用前述命令核验来源和封存状态。分子乘各桶权重后才可以相加。以全部起飞次数直接相除会改变问题。

```python
from pathlib import Path
from struct import iter_unpack

weights = (720, 348, 435, 580, 870)
total = [0, 0]
for block in range(1, 10):
    raw = Path(f"runs/1151/H{block:02}.bin").read_bytes()
    assert len(raw) == 144
    for row in iter_unpack(">10H", raw[:80]):
        for arm in range(2):
            total[arm] += sum(weights[j] * row[arm*5+j] for j in range(5))
a, b = total
print(*(100*x/150336000 for x in (a, b, a-b)))
```

[链格式](../autocurriculum/altitude/evidence.py)使用 SHA-256。计划后的每个校验都依次输入 `b"AutoCurriculum/1151/1\0"`、32 字节程序标识、含扩展名的 ASCII 文件名、零字节、前一份文件末 32 字节和本份有效载荷。练习校验的载荷为 36 份 T 及全体匹配有效载荷拼接后的 SHA-256。V 的载荷为六组 T、Y 依次交错拼接后的 SHA-256。这里取 1150 文件去掉编号或标识及末 32 字节的内容。H 的载荷为该文件前 112 字节，末索引的载荷为九个 H 的链校验按序拼接。单独的索引指针又绑定 18 份完整文件的串联摘要与提交号。

[评分器](../autocurriculum/altitude/scoring.py)每个拆分从 `b"AutoCurriculum/1151/1\0trajectories\0"` 与拆分名开始计算 SHA-256。每名学生依名单写入 8 字节种子。每桶写入从零起的 1 字节序号和 2 字节题数。多字节整数均为大端。每题先写高度、速度加 32、燃料，各 1 字节。接下来是实时六序和同伴六序。每次飞行依次写步数、结局、终态三字节、逐步候选掩码和逐步推力。结局 1–4 分别为软着陆、坠毁、越界、超时。首次失效之后仍沿实际策略走到终点。H 的轨迹摘要取四个拆分摘要按序拼接后的 SHA-256。

**摘要只能用于比对。** 恢复动作必须从原始输入、程序和种子重演。运行 1151 时四位数目录最初只有 2,007 字节余量。为写回和一个中断前缀各保留 144 字节，加上正式材料最多占 1,884 字节。派生报告不保存训练副本、策略表或全体逐人逐题的结果矩阵。

## 完整报告生成后再复查单次起飞

```sh
python -S -B run.py altitude case --list
python -S -B run.py altitude case --panel SH --list
python -S -B run.py altitude case --example live_only --replacements
python -S -B run.py altitude case --example peer_only --order 012
python -S -B run.py altitude case --example neither --replacements --json
python -S -B run.py altitude case --split NH01 --student 1 --start 24 -4 10 --step 14000 --order 201 --replacements
```

按 [选例规则](../configs/altitude-diagnostics.json)先选高空，再查过渡带，最后查原留出题。例子有所在高度带标记。`neither` 表示两臂均未六序全成，`both_zero` 要求两臂连单序成功也没有。若三带都没有该类位置，名单说明缺失，不能另找替代。手动指定的起点也可以物理无解，或是该人的非留出原题，这些试飞均在主估计之外。

程序只复原相邻的一对学生，各自两个臂，合计 160,000 步。选较早帧时，练习暴露只算截至该帧已经计费的动作前状态。`*` 标出首次失去软着陆机会的动作。`--replacements` 对该动作的每一种其他合法推力分别重飞，之后按原表及原顺序查新状态。替换结果属于探索。

离线页可在本地直接打开。选课表、学生、起始高度、初速度、燃料、优先顺序和练习步数，下载本题 JSON 与命令行 `--replacements --json` 对照。地址中的 `#` 后缀保存选择。浏览器需要本地 Web Crypto 支持来核验题单和学生摘要。核验失败时不提供回放，不把缺失策略当成空行。停用脚本时只提供明确标记的静态主结果。

## 重演整组与重建报告

```sh
python -S -B run.py altitude replay --split NH01 --reference
python -S -B run.py altitude replay --reference --pooled --minutes 300
python -S -B run.py altitude analyze --panel NH --check --minutes 360
python -S -B run.py altitude analyze --panel SH --check --minutes 360
python -S -B run.py altitude report --check --minutes 600
```

第一条会重演包含 NH01 的四个完整拆分，以便验证有序轨迹摘要。第二条先用参考实现重演全组练习和合并匹配，再逐块复核原 355 题和高空训练后策略。后两种 `analyze` 逐组重建全部描述性结果，分别与报告比对。`report --check` 合并了两组重建和页面核验，不必与两条 `analyze` 重复运行。安装了 Node.js 时，给 `analyze` 或 `report` 加 `--cross-engine` 可逐个拆分另用 JavaScript 重建两臂，再核实三个高度带的动作、首失及探索摘要。两种实现共享研究定义、输入与序列化约定。

若完整原件可用但派生材料不存在，运行 `python -S -B run.py altitude report --minutes 600` 可从头构建。也可以先分别执行不带 `--check` 的 NH 与 SH `analyze`，再依次运行 `combine` 和 `render`。完整组的中间文件只含派生汇总。已发布的文件若与重建不同，程序报告差异并保留原件。

`--minutes` 约束整条命令，内部另有 145 秒小批上限。完整分析可能需要数小时。多条长任务应串行。停止标记受保护。练习合并若中断要从第一组重来，正式原题核验和高空评分只复用连续的完整块。诊断重建若中断则从受影响样本的第一组重来。主项复算不需要重新写入任何运行记录。重演成本另计，同一名学生不增加样本量。
