# AutoCurriculum

[简体中文](README.zh-CN.md) · [New students](report/replication.html#lang=en) · [Six-order replay](report/retention.html#lang=en) · [Action priority](report/orders.html?lang=en) · [Personal feedback](report/support.html?lang=en) · [025 study](report/adapt.html?lang=en) · [019 replication](report/precision.html?lang=en) · [First different lesson](report/choices.html?lang=en) · [Flight comparison](report/practice.html?lang=en) · [Original flight lab](report/index.html?lang=en) · [Change log](CHANGELOG.md)

In AutoCurriculum, a simulated student uses tabular Q-learning to land a vehicle. A teacher chooses the next exercise based on the student's completed flights. Would that student do as well following a peer's practice schedule? The simulator uses integer arithmetic, synthetic launches and an equal budget for every course.

## 034 · Can the same students land from higher starts?

**Practice matched across all 36 NH splits. The high-start comparison is still unmeasured.** A reference implementation reconstructed 40,000 practice steps for each of 720 students on both courses. The [practice receipt](runs/1151/practice.bin) binds the histories and pooled checks to the original inputs. The first six original evaluations also matched. Five more six-split blocks remain.

Of 600 starts at heights 21–24, **394 admit a soft landing**. At 38 of those, one or more legal first moves make landing impossible. Every legal first move preserves a route on the other 356. These are physical limits. The actual first mistakes depend on the two policies.

[Check the evidence](docs/altitude-status.md) with `python -S -B tools/altitude_progress.py --json`. The [protocol](docs/altitude-protocol.md) requires the full original evaluation before any higher-start scoring. **033 remains the latest completed comparison.**

## 033 · Do new students reproduce the six-order gain?

**Yes, on the same task population.** With 720 new student seeds, the live teacher led by **0.243052 percentage points**. It won **33 of 36** fresh splits. The registered rule required matched practice, a positive lower limit and at least 27 wins. Every split passed the practice checks.

| Study | Live | Peer | Gap in points | 95% interval | Split wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| 032 · SH | 99.621518% | 99.482105% | +0.139413 | [+0.082540, +0.200779] | 27 / 2 / 7 |
| 033 · NH | 99.604343% | 99.361291% | +0.243052 | [+0.185100, +0.300494] | 33 / 1 / 2 |

After 40,000 steps the **same student on the same launch** had to land with all six action priorities. Only then did we average over launches, five equally weighted buckets, students and splits. The [live teacher](configs/support/1127.json) saw only this student's completed practice. The peer course followed the partner's recorded lessons. The two arms used the same student seed and [fuel grouping](configs/practice/089.json).

[Open the bilingual replay](report/replication.html#lang=en) locally in Chrome or Edge. The single HTML file works offline. GitHub displays its source. Compare a [live-only success](report/replication.html#lang=en&case=live_only&to=replay) with a [peer-only success](report/replication.html#lang=en&case=peer_only&to=replay). Both examples start at (2, 1, 2) in NH01 with different students. At priority 012 both arms land in each example. Switch to 102 and only live lands in the first example, only peer in the second.

[![New and old six-order rates, intervals, wins and a paired replay](docs/replication-en.png)](report/replication.html#lang=en)

**The last bucket contributed about 97% of the gap.** [Omitting B5](report/replication.html#lang=en&to=buckets) leaves a lead of just 0.009172 points, with 10 wins, 25 ties and one loss. Across all five buckets, 329 students did better with live practice, 283 tied and 108 did better with the peer course. In [NH34](report/replication.html#lang=en&split=NH34&to=splits) the peer course led by 0.114286 points.

All 1,780 distinct held-out starts had appeared somewhere in SH. We tested new assignments and students on a fixed task space. The larger gap in NH came with slightly lower live success and a larger drop in peer success. The studies use different students and do not establish a change in teacher quality.

From the repository root, the first two commands read sealed evidence without training. The last regenerates an entire split before showing one case. The core uses the Python standard library. `python run.py demo` runs a small original lesson.

```console
python -S -B run.py replication summary
python -S -B tools/replication_endpoint.py
python -S -B run.py replication case --example prior_1 --order 210
```

[Results and failures](docs/replication-results.md) · [Study design](docs/replication-protocol.md) · [Student roster](configs/replication-roster.json) · [Tables](docs/replication-tables.md) · [Reconstruction](docs/replication-records.md) · [Validation](docs/replication-validation.md) · [Per-split results](report/replication_splits.csv)

## 032 · Can the same student land from the same start under all six orders?

**Yes, a little more often with the live teacher.** At 40,000 steps on SH, live 1127 passed all six on **99.621518%** of weighted student–start pairs, against **99.482105%** for the peer schedule. Both use fuel grouping 089. The paired difference was **+0.139413 percentage points** with a nominal 95% bootstrap interval of **[+0.082540, +0.200779]**. The 36 splits gave **27 wins, 2 ties and 7 losses**, exactly meeting the registered win requirement. Keep **1127 × 089** in the original setting.

The preceding study asked about the six column averages. Here each start must pass **every** column before averaging. The [hand examples](docs/retention-replay.md#a-strict-upper-bound-using-the-actual-flight-rules) show why the answers can differ. The analysis reuses 720 paired students and 355 starts per student with equal weight on five buckets. It adds no training and no independent cohort.

For sustained coverage, a start must pass at the selected checkpoint and every saved checkpoint after it. The normalized area favored live by **0.353324 points** and was higher on all 36 splits. This exploratory comparison keeps final failures in the denominator. It cannot establish what happened between the 21 checkpoints or show that every student learned earlier.

```console
python run.py retention summary --minutes 10
python run.py retention case --example harm
```

**A useful pair to replay.** In SH01 at (4, 1, 3), [one student benefits](report/retention.html#split=SH01&seed=5399198701&b=5&i=6&arm=peer&vs=peer&frame=20&scope=both&order=102&lang=en) and [another does worse](report/retention.html#split=SH01&seed=5795890509&b=5&i=6&arm=live&vs=peer&frame=20&scope=both&order=102&lang=en). With 012 both land in both arms. Change to 102 and compare the first thrust. Across all students, the endpoint favors live for 242, ties for 368 and favors peer for 110.

![The local replay compares two six-order histories and their first different thrust](docs/retention-en.png)

Open the HTML on your computer to use the controls. The page contains the selected policies and all 15 downloads. GitHub's file preview shows the source.

[Protocol](docs/retention-protocol.md) · [Findings and counterexamples](docs/retention-results.md) · [Tables](docs/retention-tables.md) · [Replay commands](docs/retention-replay.md) · [Checks and limits](docs/retention-validation.md) · [Case index](report/retention_cases.csv)

## 031 · Does the teacher still lead if action priority changes?

**On fuel map 089, all six common orders support live teacher 1127 over the peer schedule.** At the final SH checkpoint the lead was 0.1508 percentage points with the original order 0→1→2. Even the weakest order 2→0→1 retained a 0.1386 point lead. The smallest of six simultaneous lower bounds was 0.0629 points. With 27 wins, 2 ties and 7 losses across partitions, this order just met the required win count. Retain **1127 × 089**.

Open the [offline flight comparison](report/orders.html?lang=en). The chart compares two arms under a shared rule. The paired landers show one student flying twice, with a fresh lookup at every state after a change. Select a student, partition, launch and checkpoint to inspect legal actions, tied choices and the first move that ruled out a landing. In [this two-step example from SH05](report/orders.html?lang=en#split=SH05&arm=live&seed=5331806928&b=4&i=2&frame=20&scope=both&order=102), the student lands after changing just the first action. Changing both actions loses the landing.

[![Six simultaneous intervals and two flights by one student under 012 and 201](docs/orders-en.png)](report/orders.html?lang=en)

**Changing only the missing-row fallback preserves the positive mean but gives just 26 wins for four orders.** The primary conclusion assumes that missing rows and ties use the same priority. A post hoc [grid of 36 separate priority pairs](docs/orders-separated.md) found a minimum lead of +0.136777 points, with 16 settings at 26 wins. For the two map reversals the [majority and mean pointed in opposite directions](docs/orders-margins.md). Map 1104 won more often but lost by larger margins.

|Final comparison|Range across orders (percentage points)|Scope|
|---|---:|---|
|1127 vs peer on 089|+0.1386 to +0.1508|Primary. SH07 and SH17 changed sign under 201|
|1127 vs fixed on 089|+0.2870 to +0.3381|Secondary. All six passed the criteria|
|1127 vs 1023 on 089|+0.1135 to +0.1286|Only 21 or 22 winning partitions per order|
|1104 vs 089 under 1127|−0.0184 to +0.0824|Point estimates reversed under 102 and 120. Both intervals crossed zero|

At the endpoint, moving from 012 to 201 narrowed the primary lead by 0.0122 percentage points. Missing rows accounted for most of that change. The missing-only, tie-only and interaction terms were −0.0095, −0.0019 and −0.0008 points. The same 26 splits favored 1127 under all six orders. Earlier results can differ. At step 6,000 the peer led narrowly under 012 and 1127 led under 210. See the [post hoc analysis](docs/orders-followup.md).

SC is a separate stress test. From height 15, velocity −4 and fuel 8, the original order landed 74/96 on 089 and 95/96 on 1104. Change thrust to 1 only on a missing first row of this question, then restore the original rule. The counts become 74/96 and 25/96. Requiring the same student to land from both heights with unique first choices gives 74/96 and 1/96 across all orders.

This is a reanalysis of existing synthetic policies. No students, training or selection stages were added. Each order applies to missing rows and ties, pairing whole partitions. See the [registered plan](docs/orders-protocol.md), [verification methods](docs/orders-validation.md), [effect table](report/orders_effects.csv) and [changed flights](report/orders_cases.csv).

The primary mean gap was +0.143806 percentage points with fresh uniform decisions and +0.143202 with a uniform draw of one common order for the entire evaluation. The lotteries gave different chances of landing at 118 positions across all endpoint arms. The [flight-level table](report/orders_random_paths.csv) retains all positions with a choice, including exact ties. With [unequal probabilities for the six orders](docs/orders-mixtures.md) and one draw for the entire evaluation, 27 to 30 partitions have positive expected gaps in the primary comparison.

```shell
python run.py orders findings --minutes 10
python run.py orders analyze --verify --minutes 10
python run.py orders report --verify --minutes 90
```

## 030 · When do two identical landings mean different things?

**On map 089, the new teacher 1127 improves both learning area and end success over a fixed course and a partner's course.** For each 40,000-step student, both comparisons met the planned practice limits across the full study. Against the previous teacher 1023, area improved. Only 21 of 36 partitions had higher end success, short of the required 27.

In [two flights from height 15](report/support.html?lang=en&panel=SC&split=SC01&seed=5624029235&origin=27&a=live&b=joint&frame=20&tick=0), both students coast first, then brake four times and land with no fuel. On 089 the first move has a unique best estimate. On 1104 the row was never visited. [One level lower](report/support.html?lang=en&panel=SC&split=SC01&seed=5624029235&origin=25&a=live&b=joint&frame=20&tick=0) coasting would lose the landing immediately. With both starts held out together, 74 of 96 live students on 089 landed from both with unique first choices. Only one did on 1104.

[![Side by side replay of two archived flights](docs/support-en.png)](report/support.html?lang=en)

[Inspect a review menu](report/support.html?lang=en#lessons) · [Compare charged practice](report/support.html?lang=en#practice) · [Download the evidence](report/support.html?lang=en#records)

The [teacher](configs/support/1127.json) reviews completed flights and draws from 24 candidates when its review gate opens. From step 8,000 it gives priority to starts where the student's own records suggest a shorter successful route. A partner receives another student's actual lesson sequence. The exchange tests whether it matters **whose** flight history the teacher used. Each donor already belongs to the live arm. Training a separate donor would cost another 40,000 steps.

The combination of 1127 and 1104 has the highest mean endpoint, but the largest difference in paid bucket share from its fixed course is 1.9295 points, above the 1.5 limit. With fixed lessons, moving from 089 to 1104 reduces unique wrong choices in only 22 of 36 partitions. The new grouping does not meet the stability requirement. At [the 21 newly shared reserves](docs/support-links.md), 295 flights that already landed on 1011 gained a unique first choice. Another 16 lost a landing with a unique first choice. Counting landings alone, switching to 1104 cost 22 at these starts.

[Study design](docs/support-protocol.md) · [Development](docs/support-development.md) · [Interpretation](docs/support-findings.md) · [Full tables](docs/support-statistics.md) · [Reproduction](docs/support-reproduction.md) · [20 registered tests](report/support_primary.csv)

<!-- support-measured-begin -->
SH uses 36 independent partitions with 720 students per method and 40,000 steps each. Area and end weight the five buckets equally. ± is the sample SD across partitions. Firm landings require a unique opening maximizer. Drop uses each bucket’s own peak. Strict errors count the first irreversible move if it was uniquely preferred.

|Course · map|Area|End %|Firm %|B5 %|Drop in pp|Strict errors|
|:---|---:|---:|---:|---:|---:|---:|
|Fixed · 089|0.960771 ± 0.003436|99.6262 ± 0.3080|99.2485|98.131|0.041|471|
|Live 1023 · 089|0.963409 ± 0.002749|99.8357 ± 0.2275|99.4205|99.179|0.021|207|
|Live 1127 · 089|0.964909 ± 0.002362|99.9643 ± 0.0539|99.5414|99.821|0.021|45|
|Peer · 089|0.962572 ± 0.002829|99.8135 ± 0.1722|99.4054|99.067|0.026|235|
|Fixed · 1011|0.962687 ± 0.002784|99.8000 ± 0.1808|99.2612|99.000|0.024|244|
|Fixed · 1104|0.962401 ± 0.002486|99.7810 ± 0.1915|99.4349|98.905|0.020|262|
|Live 1127 · 1104|0.965853 ± 0.001911|99.9897 ± 0.0195|99.6198|99.948|0.003|10|
|Peer · 1104|0.964028 ± 0.002140|99.9032 ± 0.0794|99.5333|99.516|0.016|122|

Differences below are in percentage points, including area multiplied by 100. The decision requires matching practice, positive adjusted lower bounds and at least 27 positive splits for both metrics. All splits enter every test. A partner transfers a live course without adapting it to the recipient.

|Contrast|Area Δ|End Δ and adjusted bounds|Max paid gap|Matched splits|Decision|
|:---|---:|---:|---:|---:|---:|
|Live 1127 · 089 − Peer · 089|+0.23374|+0.15079 [+0.07857, +0.24048]|0.0896|36/36|Gain|
|Live 1127 · 089 − Fixed · 089|+0.41385|+0.33810 [+0.20159, +0.49524]|1.2189|28/36|Gain|
|Live 1127 · 089 − Live 1023 · 089|+0.15003|+0.12857 [+0.03651, +0.24841]|0.2676|36/36|Unresolved|
|Live 1127 · 1104 − Peer · 1104|+0.18244|+0.08651 [+0.05000, +0.12937]|0.0735|36/36|Gain|
|Live 1127 · 1104 − Fixed · 1104|+0.34516|+0.20873 [+0.12381, +0.30714]|1.9295|10/36|Unmatched|

Independent feedback on 089 · **Gain**. On 1104 · **Unmatched**. In B5, live on 089 alone landed in 230 paired cases and the partner alone in 40. The separate two-launch study SC has 96 students per method.

[Live lands · SH15 · 14 / −4 / 8](report/support.html?lang=en&panel=SH&split=SH15&seed=5410892248&origin=28&a=live&b=peer&frame=20&tick=0) · [Partner lands · SH07 · 10 / −2 / 6](report/support.html?lang=en&panel=SH&split=SH07&seed=5526187616&origin=15&a=live&b=peer&frame=20&tick=0)
<!-- support-measured-end -->

## 025 · Which lesson should this student revisit?

**Personal feedback helped on the original fuel map 089.** Under a common 40,000-step budget, live teacher 1023 improved both learning area and final success over the fixed profile and over a partner’s prerecorded course. At the endpoint it gained 0.1999 percentage points over fixed and 0.0714 over the partner. Both comparisons passed the planned practice checks. Direct comparison with the older live teacher 106 remains inconclusive.

Open [one win](report/adapt.html?lang=en&case=live-peer_strict_won) and [one loss](report/adapt.html?lang=en&case=live-peer_strict_lost) for the same two teaching conditions. The first student saves fuel at launch and lands with none left. The other student burns too soon. A separate [training decision](report/adapt.html?lang=en#lesson) shows how the teacher picked a review from eight candidates after looking at the student's completed flights.

The new map 1011 produced the highest mean area and endpoint when paired with 1023. Under fixed practice, strict errors fell from 730 to 381, but only 24 of 36 partitions improved. At [height 15](report/adapt.html?lang=en&case=focus_gain), only 3 of 190 successful live flights on 1011 started with a unique preference. Another 64 started with a tie and 123 used the default coast in an unvisited row. At [height 14](report/adapt.html?lang=en&case=braking) coasting costs the chance to land. The full fuel claim and the independent endpoint benefit of feedback with 1011 remain unresolved.

[![Two recorded flights at their first different move](docs/adapt-en.png)](report/adapt.html?lang=en)

[Check practice shares](report/adapt.html?lang=en#practice) · [Inspect the launch evidence](report/adapt.html?lang=en#fuel) · [Compare two identical openings](report/adapt.html?lang=en#late)

[Protocol](docs/adapt-protocol.md) · [Fuel grouping](docs/adapt-fuel.md) · [Teacher selection](docs/adapt-teacher.md) · [Verification](docs/adapt-audit.md) · [Findings](docs/adapt-findings.md) · [12 primary tests](report/adapt_primary.csv)

<!-- adapt-measured-begin -->
Each arm has 1,152 students across 36 partitions with 32 paired seeds each. There are 40,000 steps per student and 322,560,000 steps overall, with no extra probes. ± gives the sample SD of partition means. Endpoint and area weight all buckets equally. Drop averages each bucket’s peak-to-end decline.

|Teacher · map|Area|End %|B5 %|Worst %|Drop in points|Strict errors|
|---|---:|---:|---:|---:|---:|---:|
|Fixed · 089|0.961301 ± 0.003995|99.6379 ± 0.2971|98.189|98.189|0.036|730|
|Live 106 · 089|0.963929 ± 0.003145|99.8318 ± 0.2185|99.159|99.159|0.013|339|
|Live 1023 · 089|0.964056 ± 0.003087|99.8378 ± 0.2180|99.189|99.189|0.017|327|
|Peer 1023 · 089|0.962929 ± 0.003641|99.7664 ± 0.2419|98.832|98.832|0.017|471|
|Fixed · 1011|0.962722 ± 0.003199|99.7907 ± 0.1802|98.953|98.953|0.026|381|
|Live 1023 · 1011|0.965511 ± 0.002211|99.9405 ± 0.0833|99.702|99.702|0.006|118|
|Peer 1023 · 1011|0.964412 ± 0.002577|99.8904 ± 0.0933|99.452|99.452|0.009|220|

Each peer follows the partner’s live sequence. Strict errors count a unique best action at the first irreversible mistake, diagnosed after training. These four tests concern personal feedback with 089.

|First minus second|Metric|Mean and adjusted interval|+ / = / −|Decision|
|---|---|---:|---:|---:|
|Live 1023 · 089 − Peer 1023 · 089|Area|+0.001127 [+0.000609, +0.001655]|30 / 0 / 6|Gain|
|Live 1023 · 089 − Peer 1023 · 089|End pp|+0.0714 [+0.0387, +0.1081]|30 / 4 / 2|Gain|
|Live 1023 · 089 − Fixed · 089|Area|+0.002755 [+0.001961, +0.003592]|35 / 0 / 1|Gain|
|Live 1023 · 089 − Fixed · 089|End pp|+0.1999 [+0.1230, +0.2837]|30 / 5 / 1|Gain|

Resample whole partitions. A stable gain needs a positive lower 99.5833% bound and at least 27 positive partitions. Teacher comparisons require a panel-wide practice match. Each numeric pair gives draws then paid steps. The last two counts are descriptive. They count matching splits and splits with both a match and higher area and endpoint. Every split enters the main comparison.

|Comparison|Mean TV %|Max gap pp|Panel match|Splits matched|Matched and ahead on both|
|---|---:|---:|---:|---:|---:|
|Live 1023 · 089 − Peer 1023 · 089|0.181 / 0.203|0.015 / 0.049|Pass|36/36|26/36|
|Live 1023 · 089 − Fixed · 089|0.137 / 1.155|0.126 / 1.026|Pass|27/36|23/36|
|Live 1023 · 089 − Live 106 · 089|0.068 / 0.368|0.062 / 0.101|Pass|36/36|16/36|
|Live 1023 · 1011 − Peer 1023 · 1011|0.190 / 0.205|0.021 / 0.050|Pass|36/36|24/36|
|Live 1023 · 1011 − Fixed · 1011|0.129 / 1.328|0.113 / 1.251|Pass|24/36|22/36|

These flights illustrate individual outcomes at the same launch and student seed.

|Launch and replay|Partition|Seed|Step|Left|Right|
|---|---|---:|---:|---:|---:|
|[10 / -2 / 6](report/adapt.html?case=live-peer_strict_won&lang=en)|LH01|3167211951|40,000|Live 1023 · 089 landed|Peer 1023 · 089 missed|
|[12 / 1 / 5](report/adapt.html?case=live-peer_strict_lost&lang=en)|LH01|3858071613|40,000|Live 1023 · 089 missed|Peer 1023 · 089 landed|
|[15 / -4 / 8](report/adapt.html?case=focus_gain&lang=en)|LH02|3215136643|40,000|Fixed · 1011 landed|Fixed · 089 missed|
|[14 / -4 / 8](report/adapt.html?case=braking&lang=en)|LH06|3507718370|40,000|Fixed · 1011 missed|Fixed · 089 missed|
|[16 / -3 / 8](report/adapt.html?case=cut-clock_lost&lang=en)|LH01|4085352441|40,000|Fixed · 1011 missed|Fixed · 089 landed|

Supplement W uses a separate 36 partitions with 16 seeds each. A late swap preserves each student’s own training through 8,000 steps, then uses the partner’s tape from the next lesson. Late area is normalized over the remaining 32,000 steps. Separate 99.5% intervals do not alter LH.

|Contrast|Late area and interval|End pp and interval|
|---|---:|---:|
|1023 late feedback|+0.000690 [+0.000254, +0.001156]|+0.0923 [+0.0357, +0.1538]|
|Early tape|+0.000088 [-0.000560, +0.000737]|+0.0013 [-0.0575, +0.0618]|
|Full feedback|+0.000778 [+0.000118, +0.001400]|+0.0936 [+0.0397, +0.1465]|
|106 late feedback|+0.000454 [+0.000091, +0.000850]|+0.0675 [+0.0040, +0.1300]|
|Difference in late effects|+0.000235 [-0.000343, +0.000813]|+0.0248 [-0.0357, +0.0893]|
<!-- adapt-measured-end -->

### Was the effect entirely due to the opening?

A separate group of 576 paired seeds kept the same first 8,000 steps, including every action and update. With 1023, using personal feedback after that point gave an average of 0.09226 percentage points more final success than switching to a partner's remaining lessons. The post-switch area difference was positive in 31 partitions and the endpoint difference in 25. Teacher 106 showed a positive average effect too. The difference between the two teachers’ late effects remains uncertain.

### Optional faster selection

To verify the timing of the selected rule, run `python tools/adapt_cost.py check`. This checks the [72 paired timing records](runs/1052/summary.json) without repeating them. The specialized implementation cut the median paired teacher time by 40.97% on 089 and 40.04% on 1011. Each student's command history and all 21 numerical snapshots matched. The corresponding reference training calls took 19.21% and 17.81% less time by the same paired measure. This timing excludes offline auditing, scoring and file writes. The [timing plan](docs/adapt-cost.md) specifies the machine-dependent limits of this measurement.

### Reproduce the decisions

Verify the [025 archive and data index](versions/025/manifest.json) locally with `python tools/package.py 025 --check-report`. The [source archive](versions/025/source.zip) contains the implementation, configuration, tests and documentation. Reuse the indexed `runs/` directories from the full checkout for a rebuild. The offline page itself contains all the data it needs.

Pause two flights at their first different move, select a different pair of conditions or unlink their training clocks to compare the same student at different times. The teaching section lets you inspect each lesson in a complete course. Reproduce the student from that course, rebuild the report and verify the saved observations without rescoring.

```sh
python run.py adapt replay-course 1042 --file report/adapt_course.json
python run.py adapt report
python tools/verify_adapt.py
python tools/verify_atlas.py
python tools/verify_lh_tables.py
python tools/verify_window.py
python tools/sync_adapt.py
```

[Export and restore](docs/adapt-records.md) · [Late swaps](docs/window-protocol.md) · [Timing](docs/adapt-cost.md). The earlier studies and their original decisions follow.

## 020 · What does personal feedback add?

**On the new partitions, live teacher 106 beat fixed schedule 089 on both learning area and final success.** When the control replayed another student's live lessons, the speed advantage held. This second comparison tests the added value of responding to the current learner. The adjusted final interval favored live teaching, but too few partitions showed a positive difference to establish a stable final advantage over the peer.

All three arms use [fuel map 089](configs/practice/089.json). Fixed 089 chooses a bucket by the clock and samples uniformly inside it. Live 106 keeps those bucket probabilities. On 55% of draws it uses completed flights to choose among eight candidate IDs. The peer follows another student's ordered starts without acting on the recipient's feedback. The experiment reuses courses produced in the live arm. Producing a separate course would cost one additional donor student.

[![Compare area and final success across Z partitions](docs/precision-en.png)](report/precision.html?lang=en)

### Who lands when the launch changes?

The same two students switch winners when the start changes. The numbered columns identify Z01 student seeds from different donor pairs. Select a cell to see which of live and peer landed at 40,000 steps. The last column counts fixed landings separately. These four cases illustrate individual variation.

<!-- precision-examples-begin -->
|Height / velocity / fuel|2232271975|2324588833|Fixed landings|
|---|---|---|---:|
|12 / +1 / 6|[Live wins](report/precision.html?lang=en&split=Z01&seed=2232271975&task=345&cp=20#starts)|[Peer wins](report/precision.html?lang=en&split=Z01&seed=2324588833&task=345&cp=20#starts)|2/2|
|14 / -3 / 7|[Peer wins](report/precision.html?lang=en&split=Z01&seed=2232271975&task=349&cp=20#starts)|[Live wins](report/precision.html?lang=en&split=Z01&seed=2324588833&task=349&cp=20#starts)|0/2|
<!-- precision-examples-end -->

Switch the comparator and measure in the [partition matrix](report/precision.html?lang=en). The slider changes the training checkpoint. **Next difference** cycles through launches where the two methods disagree for this student.

### 019 · Complete Z replication results

<!-- precision-measured-begin -->
Z kept the teaching rule, bins, 40,000 steps per student and decision thresholds. Each of 36 new partitions has 32 paired seeds and three methods, giving 3,456 students. Live teaching cleared 3/4 gain tests and 2/2 exposure checks. The ± values are sample standard deviations of partition means. Training includes exploration. Other success rates use held-out starts.

|Method|Area|Final %|B5 %|Worst %|Drop, pp|Training %|Higher starts %|
|---|---:|---:|---:|---:|---:|---:|---:|
|Live 106|0.962812 ± 0.003213|99.7465 ± 0.2386|98.733|98.733|0.015|46.915|81.954|
|Peer schedule|0.961870 ± 0.003673|99.6771 ± 0.2799|98.385|98.385|0.022|47.008|81.492|
|Fixed 089|0.960448 ± 0.004078|99.5303 ± 0.3721|97.651|97.651|0.034|47.561|80.740|

Area uses normalized trapezoids. Final success weights the five buckets equally. Resample whole partitions 32,000 times. A stable gain requires a positive lower bound of the 99.375% adjusted interval and at least 27 positive partitions. Each comparison also requires matched practice.

|Live 106 minus|Measure|Mean and adjusted interval|Up / tied / down|Decision|
|---|---|---:|---:|---|
|Peer schedule|Area|+0.000942 [+0.000387, +0.001463]|30 / 0 / 6|Gain|
|Peer schedule|Final, pp|+0.0694 [+0.0233, +0.1245]|24 / 4 / 8|Unresolved|
|Fixed 089|Area|+0.002365 [+0.001803, +0.003055]|36 / 0 / 0|Gain|
|Fixed 089|Final, pp|+0.2163 [+0.1285, +0.3304]|31 / 4 / 1|Gain|

The mean donor prefix covered 99.129% of the longer schedule. Mean variation by launch was 0.674%. At 38,000 steps, the last checkpoint before any tail reuse, live minus peer was +0.0660 pp. The largest full-run step-share gap from fixed was 1.133 pp. Local checks passed in 36/36 partitions for peer and 26/36 for fixed. The primary analysis keeps all partitions.

Mean final tie counts across the four registered eight-seed blocks compared with the full 32 were 7.50 → 4 for peer and 5.25 → 4 for fixed. These blocks are nested in the full panel. Only the complete panel determines the result.

Omitting one distinct launch wherever it occurred and recalculating bucket means gave 27–33 positive final partitions against fixed and 21–26 against peer. This sensitivity check leaves the primary results unchanged. Of 511 strict live errors, 478 burned fuel when coasting was viable. Live landed in just 7/288 final attempts at height 15, velocity −4 and fuel 8.

### Which lesson changed?

In 144 of 144 R pairs, the first unequal lesson had the same window, bucket, initial proposal, gate and ordered menu. For R01 · 1 the first 24 lessons matched. On draw 25 the students received IDs 33 and 44. This illustrates feedback. Held-out comparisons measure its effect.

The lighter rule reproduced all 2,183,264 decisions. With six alternating pairs on each of 36 histories, median teaching times were 92.75 and 68.22 ms. The median paired reduction was 26.29%, with 36/36 histories faster. It met the criteria for optional use in new training. The timings cover only the local teacher loop. All original experiments retain their original implementation.
<!-- precision-measured-end -->

[Lesson 25](report/choices.html?lang=en&split=R01&pair=1) · [Timings and API](docs/PERF.md) · [Z registration](docs/precision-protocol.md) · [All comparisons](report/precision_intervals.csv) · [Findings and failures](docs/precision-findings.md) · [Reproduction and data](docs/precision-records.md) · [Training lock](runs/123/lock.json)

```sh
python run.py precision replay --batch Z01-2415808692-2425217410 --minutes 3
python run.py precision report --minutes 15
python tools/verify_precision.py --minutes 15
python run.py choices --check
python tools/bridge_cost.py --summary
python tools/sync_precision.py
```

Each Z batch contains six students. Training verifies every action, course and Q checkpoint digest and preserves all maximizing legal actions at every checkpoint. Regenerate numerical Q tables by seed. The report reads stored scores. Z, R and T keep separate decisions. Launch lists are disjoint within each partition. Different partitions can share starts. Meeting the practice limits cannot ensure identical visits to intermediate states.

## 018 · Live feedback and fuel groups on R

On R, live 106 passed both area tests. The first 8,000 steps contributed 57% of the lead over the peer. Neither final comparison passed the required count of positive partitions. With the same fixed profile, changing the fuel map from 048 to 089 reduced strict errors by 215 and improved final success.

[![Compare paired flights and inspect the last training draw](docs/practice-en.png)](report/practice.html?lang=en)

Try [the early checkpoint](report/practice.html?lang=en&example=early), [a final win](report/practice.html?lang=en&example=gain) and [a final miss](report/practice.html?lang=en&example=miss). Move the training slider to compare policies at different stages. The sidebar explains the last actual training draw. The two vehicles fly separately from the same held-out launch.

The [106 teacher](configs/practice/106.json) keeps the frozen probabilities over buckets. For the first 8,000 steps it favors observed transitions to rows that subsequently acquired evidence of a successful landing. It also seeks unopened training IDs and rows with little coasting practice. Its only information comes from completed lessons. A fixed peer schedule copies another student's live choices in order, isolating the value of adapting to the current student. All three use [fuel grouping 089](configs/practice/089.json). The other two fixed arms keep the same time profile with older bins.

<!-- practice-measured-begin -->
Each of 36 independently drawn partitions uses eight paired students per method and 40,000 steps per student. Live practice cleared 2 of four gain tests and 2 of two exposure checks. The ± values are sample standard deviations of partition means. Training includes exploration. Other performance columns use held-out starts.

|Method|Area|Final %|B5 %|Worst %|Strict errors %|Drop, pp|Training %|
|---|---:|---:|---:|---:|---:|---:|---:|
|Live 106|0.96338 ± 0.00352|99.772 ± 0.273|98.859|98.859|0.228|0.016|47.034|
|Peer schedule|0.96156 ± 0.00413|99.690 ± 0.266|98.452|98.452|0.310|0.016|47.109|
|Fixed 089|0.96035 ± 0.00394|99.536 ± 0.350|97.679|97.679|0.464|0.063|47.559|
|Fixed 048|0.95264 ± 0.00512|99.110 ± 0.477|95.565|95.565|0.890|0.382|46.979|
|Fixed 013|0.93559 ± 0.00692|98.493 ± 0.715|92.649|92.616|1.066|0.417|46.623|

Each test resamples whole partitions 32,000 times. Stable gains need a positive lower limit of the 99.375% adjusted interval and at least 27 positive partitions. Losses reverse that rule. A strict error is a uniquely preferred wrong action in a trained row at the first irreversible step. The denominator covers all held-out starts with equal bucket weights. Error reduction subtracts the newer rate from the older rate.

|Difference|Measure|Mean and adjusted interval|Up / tied / down|Decision|
|---|---|---:|---:|---|
|Live 106 − Peer schedule|Area|+0.001823 [+0.000709, +0.002978]|30 / 0 / 6|Gain|
|Live 106 − Peer schedule|Final, pp|+0.0813 [+0.0258, +0.1488]|23 / 7 / 6|Unresolved|
|Live 106 − Fixed 089|Area|+0.003029 [+0.001854, +0.004280]|31 / 0 / 5|Gain|
|Live 106 − Fixed 089|Final, pp|+0.2361 [+0.1230, +0.3571]|24 / 9 / 3|Unresolved|
|Fixed 013 − Fixed 048|Fewer strict errors, pp|+0.1769 [-0.0646, +0.4346]|20 / 2 / 14|Unresolved|
|Fixed 048 − Fixed 013|Final, pp|+0.6174 [+0.3470, +0.9018]|28 / 1 / 7|Gain|
|Fixed 048 − Fixed 089|Fewer strict errors, pp|+0.4252 [+0.2639, +0.5860]|30 / 1 / 5|Gain|
|Fixed 089 − Fixed 048|Final, pp|+0.4252 [+0.2639, +0.5860]|30 / 1 / 5|Gain|

The mean shared prefix with the donor is 99.211%. Mean total variation by launch is 0.622%. The largest whole-run step-share gap between live and fixed 089 is 1.248 pp. Applying the same limits within partitions gives 36/36 passes for peer and 28/36 for fixed. This descriptive check keeps every partition.

Under the fixed profile, bins 013, 048 and 089 had 547, 449 and 234 strict errors respectively. Counts locate failures. Paired partition differences determine the statistical conclusions.
<!-- practice-measured-end -->

[All 28 trials](docs/practice-development.md) · [How to reproduce](docs/practice-records.md) · [Exposure checks](report/practice_local.csv) · [Action errors](report/practice_errors.csv) · [Fuel sharing](docs/practice-sharing.md) · [Descriptive checks](docs/practice-robustness.md)

The [most frequent live miss](report/practice.html?lang=en&split=R02&seed=1466909447&task=349&cp=20&left=live&right=yoked) started at height 15, velocity −4 and fuel 8. Only two of 56 live flights landed. This student had 208 visits to the row, none at exactly eight units. It preferred thrust one when only coasting permitted a soft landing. One additional unit would have made thrust one viable. The physical check runs after scoring and remains unavailable to the teacher.

```sh
python run.py practice explain --job R01-1609861994-live --step 2000
python run.py practice report --minutes 15
python tools/verify_practice.py --minutes 15
python tools/sync_practice.py
```

## Earlier feedback study · 016

[![Two students fly from the same state](docs/feedback-en.png)](report/feedback.html?lang=en)

The [live teacher](configs/feedback/068.json) counts visits to each visible state bin, including states encountered mid-flight. On review draws it selects the least visited bin among eight familiar launches. The time profile uses the same bucket probabilities. The peer schedule follows a partner's precomputed list in order. Generating that list separately costs one donor run. Here the live group supplies those records.

<!-- feedback-measured-begin -->
**Live teacher 068 did not reliably outperform both fixed controls.** Both exposure checks passed. Neither difference from the peer schedule cleared the rule. Final success was lower than under the time profile. The time profile with fuel bins 048 had the highest final success.

There are 24 new partitions and eight paired seeds per partition. Each student trains for 40,000 steps with no extra probes. The ± values are sample standard deviations of partition means. Final, B5, strict errors and drop use held-out starts. Training includes exploration.

|Method|Area|Final %|B5 %|Strict errors %|Drop, pp|Training %|
|---|---:|---:|---:|---:|---:|---:|
|Live 068|0.95241 ± 0.00482|98.863 ± 0.540|94.315|1.137|0.658|47.135|
|Peer schedule|0.95096 ± 0.00489|98.836 ± 0.535|94.182|1.164|0.625|47.001|
|Time profile|0.95281 ± 0.00533|99.131 ± 0.492|95.655|0.869|0.429|46.986|
|Time profile · 013 bins|0.93664 ± 0.00656|98.603 ± 0.568|93.065|1.087|0.483|46.534|
|Shuffled cycles|0.95349 ± 0.00460|99.094 ± 0.439|95.491|0.906|0.391|46.958|
|Uniform buckets|0.94686 ± 0.00609|98.882 ± 0.588|94.420|1.118|0.353|50.652|
|031 · 013 bins|0.93619 ± 0.00692|98.590 ± 0.555|92.991|1.091|0.365|46.721|

The six primary tests resample whole partitions and use 99.1667% adjusted intervals. Stable gains need a positive lower bound and at least 18 positive partitions. Losses use the reverse rule. Crossing zero does not imply equivalence. A strict error is a unique maximum on a trained row at the first unrecoverable move. Rates use all flights with equal bucket weights.

|Difference|Measure|Mean and adjusted interval|Up / tied / down|Decision|
|---|---|---:|---:|---|
|Live 068 − Peer schedule|Area|+0.00145 [-0.00019, +0.00325]|16 / 0 / 8|Unresolved|
|Live 068 − Peer schedule|Final, pp|+0.027 [-0.214, +0.256]|14 / 0 / 10|Unresolved|
|Live 068 − Time profile|Area|-0.00040 [-0.00257, +0.00177]|12 / 0 / 12|Unresolved|
|Live 068 − Time profile|Final, pp|-0.268 [-0.494, -0.057]|6 / 0 / 18|Loss|
|Time profile · 013 bins − Time profile|Fewer errors, pp|+0.218 [-0.042, +0.471]|16 / 1 / 7|Unresolved|
|Time profile − Time profile · 013 bins|Final, pp|+0.528 [+0.267, +0.810]|21 / 1 / 2|Gain|

The peer schedules shared a mean prefix of 99.107% with their donors. Mean total variation over starts was 0.690%. Pooling fuel from 6 upward under 048 reduced the time profile's raw strict error count from 367 to 292. Final success improved reliably. The strict error rate did not clear the rule.
<!-- feedback-measured-end -->

[Protocol](docs/feedback-protocol.md) · [All design trials](docs/feedback-development.md) · [Reproduction and data](docs/feedback-records.md) · [Paired intervals](report/feedback_intervals.csv) · [Errors](report/feedback_errors.csv)

```sh
python run.py feedback explain --job T01-743690193-live
python run.py feedback export --job T01-743690193-live --file exports/course.json
python run.py feedback replay --file exports/course.json
python run.py feedback report
python tools/verify_feedback.py
```

Each export needs a fresh filename. Replay uses the recorded starts and original seed. The episode outcomes, actions and all 21 Q-table hashes must agree. Rebuilding reads stored observations. The independent verifier checks recorded trajectories, exposure and the six registered intervals.

## Independent starting partitions

<!-- split-measured-begin -->
**Partial fuel sharing improved both learning area and final success. With that representation fixed, teacher 031 improved both again over uniform sampling.**

The confirmation study uses 16 new starting partitions with eight paired training seeds each. Each of the seven methods trains 128 students for 40,000 interactions each. Every row except the original reference uses partial sharing. The 355 held-out starts in each split are scored greedily at 21 checkpoints. Training success includes exploration.

|Teacher|Area|End %|B5 %|Worst %|Drop, pp|High %|Train %|
|---|---:|---:|---:|---:|---:|---:|---:|
|Uniform · original bins|0.85839 ± 0.01059|96.09 ± 1.17|83.48|83.46|0.36|77.11|48.92|
|Uniform · partial|0.92539 ± 0.00916|97.47 ± 1.24|87.41|87.41|0.52|78.80|50.36|
|Adaptive 031|0.93198 ± 0.00938|98.29 ± 0.97|91.52|91.48|0.36|80.08|46.66|
|No feedback|0.92736 ± 0.00956|97.73 ± 1.08|88.71|88.71|0.46|78.93|49.57|
|Learning progress|0.92129 ± 0.00994|97.40 ± 1.21|87.01|87.01|0.48|78.51|50.39|
|Fixed stages|0.81461 ± 0.01091|96.93 ± 1.20|84.78|84.78|0.29|80.08|49.15|
|Rolling|0.79724 ± 0.00907|97.28 ± 0.88|86.54|86.54|0.43|81.71|51.35|

The largest area was for **Adaptive 031**, highest end success for **Adaptive 031** and largest mean drop for **Uniform · partial**. These are descriptive ranks. The ± values are sample standard deviations of split means. Drop averages each bucket's peak-to-end decline. High uses the 415 starts at heights 17–20.

### Prespecified comparisons

A stable gain needs a positive lower bound in the adjusted 98.75% interval and at least 12 positive splits. The 20,000 bootstrap draws resample whole partitions. A gain on one endpoint does not establish an overall win.

|Difference|Endpoint|Mean and adjusted interval|Positive / tied / negative|Lowest split|Decision|
|---|---|---:|---:|---|---|
|Partial − original|Area|+0.06701 [+0.06095, +0.07280]|16 / 0 / 0|S05 · +0.04882|Gain|
|Partial − original|End, pp|+1.39 [+0.86, +1.98]|16 / 0 / 0|S05 · +0.13|Gain|
|Adaptive − uniform|Area|+0.00659 [+0.00381, +0.00957]|16 / 0 / 0|S02 · +0.00026|Gain|
|Adaptive − uniform|End, pp|+0.81 [+0.40, +1.31]|15 / 0 / 1|S08 · −0.31|Gain|

**What feedback added.** Against its own feedback-free schedule, 031 changed area by +0.00462 [+0.00219, +0.00686] and end success by +0.55 [+0.27, +0.85] percentage points. The two schedules allocated 41.3% and 25.5% of starts to B5. This comparison combines real-time adaptation and the resulting shift in average practice frequency.

**Against fixed stages.** The respective gains were +0.11738 [+0.11363, +0.12116] in area and +1.36 [+1.01, +1.74] percentage points at the endpoint. These two additional contrasts use descriptive 95% intervals.

**One failure mode.** B5 accounts for 380 of 031's 386 held-out endpoint misses. The most frequent failed start, `(14, -4, 8)`, failed on 39 of its 40 appearances. The higher-start score was 80.08%. A triple can appear on multiple partitions or along a training path.

**Time spent on B5.** The [draw probabilities](report/multisplit.html?lang=en#allocation) adapt to completed training flights. B5 received 41.31% of starts and 38.54% of steps with 031. Uniform allocated 20.07% of starts and 18.62% of steps.

At the first irreversible action, 105 misses had no Q row, 35 had tied maximizers and 246 had a unique best action. [Inspect S08](report/multisplit.html?lang=en&error=s08#failures) or read the [retrospective analysis](docs/multisplit-failures.md) and [all four methods' misses](report/split_misses.csv).
<!-- split-measured-end -->

<!-- origin-measured-begin -->
### Do repeated starts explain the gains?

The 16 confirmation partitions assessed 1,741 of 1,782 feasible starts. This post-hoc check averages all paired results at each distinct start. The 41 unassessed starts have no scores. Only the original split means enter the registered tests.

|Difference|Unique within bucket, area|Final, pp|All unique starts, area|Final, pp|
|---|---:|---:|---:|---:|
|Partial minus original|+0.06782|+1.520|+0.06810|+1.044|
|031 minus uniform|+0.00569|+0.732|+0.00181|+0.363|

Relative to uniform, 031 improves area on 350 starts, ties on 682 and loses on 709. The larger gains on B5 outweigh many smaller losses. Try [changing the B5 weight](report/multisplit.html?lang=en#origins), inspect [two neighboring starts](report/multisplit.html?lang=en&origin=15,0,6#atlas) or see the [calculation](docs/origins.md) and [full grid](report/split_origins.csv).

The map gives access to all 318,080 saved final flights. Pick a start, partition and seed, or [replay the 007 example](report/multisplit.html?lang=en&flight=4,1,2&split=S07&contrast=uniform-original#flight). Only the eight preselected starts per partition have the entire timeline.
<!-- origin-measured-end -->

<!-- matched-measured-begin -->
### Does live feedback beat a fixed practice profile?

A [separate registration](docs/matched-protocol.md) used 16 fresh partitions and five paired seeds each. A fixed timetable follows the mean bucket draws of the 24 earlier 031 development students in each 2,000-step window. Fitting reuses 960,000 historical interactions. Each of the 240 new students gets 40,000 steps.

|Method|Area|End %|B5 starts %|B5 steps %|Teacher ms|
|---|---:|---:|---:|---:|---:|
|Adaptive 031|0.93825 ± 0.00603|98.70 ± 0.46|42.20|39.71|74.9|
|Fixed profile|0.93738 ± 0.00932|98.75 ± 0.91|42.26|39.66|16.7|
|Uniform · partial|0.92573 ± 0.00816|97.78 ± 0.76|19.95|18.65|12.1|

The profile met the matching criteria. The mean total variation across windows was 0.0208 and the B5 draw gap was 0.065 percentage points. Teacher time is the mean per student in this cohort.

031 minus the fixed profile gave an area difference of +0.00088 [−0.00232, +0.00395] and an endpoint difference of −0.054 [−0.369, +0.323] percentage points. The adjusted intervals are 97.5% with whole partitions resampled. **An advantage on both endpoints was not established. This does not show equivalence.**

[Interactive comparison](report/multisplit.html?lang=en#profile) · [Exposure](report/matched_exposure.csv) · [Paired results](report/matched_effects.csv) · [Reproduction](docs/matched-records.md)
<!-- matched-measured-end -->

[![Replay two archived policies under the same launch conditions](docs/pair-en.png)](report/multisplit.html?lang=en)

Open [the paired lab](report/multisplit.html?lang=en) locally. Switch either teacher, drag the checkpoint control or step through individual commands. The two students face the same held-out start. The sidebar explains separate **training** draws. Try a [successful case](report/multisplit.html?lang=en&example=gain) and a [counterexample](report/multisplit.html?lang=en&example=miss). The examples were chosen after scoring and do not determine the estimates.

The [split plots](report/multisplit.html?lang=en#splits) link each partition to its eight training pairs. Use the [practice heatmap](report/multisplit.html?lang=en#learning) to inspect an individual bucket and time window. The [teacher selection](report/multisplit.html?lang=en#selection) lists all 18 adaptive designs, including regressions. Four development splits, four selection splits and 16 confirmation splits have separate roles. All partitions share one finite population of possible starts.

<!-- cost-measured-begin -->
### Inspect a training draw

Run `python run.py coach --step 8000` to see recent wins, smoothed rates, time weights and draw probabilities for the lesson covering step 8,000. A new weight takes effect at the next draw if the clock changes during a flight.

[Incremental scoring](autocurriculum/multi/policy_cached.py) matched the frozen teacher on all 1,846,358 draws from 256 histories. It was faster on 24/24 development logs. The median paired reduction in teacher-loop time was 56.2%. The timings exclude student updates and physics. The studies retain their original costs. [Timing and verification](docs/PERF.md)
<!-- cost-measured-end -->

### Running and verifying

Python 3.10 or newer with its standard library is enough. From the full checkout run the following commands. Windows users can substitute `.\run.cmd` for `python run.py`.

For a read-only check of the 013 source archive, raw records and generated reports, run `python tools/package.py 013 --check-report`. The commands below also rebuild and independently verify the new studies.

```sh
python run.py demo
python run.py smoke
python run.py matched report
python run.py multi report --run 041
python tools/verify_multisplit.py
python tools/verify_matched.py
python tools/teacher_cost.py
python tools/sync_multisplit.py
```

The [reproduction guide](docs/multisplit-records.md) covers new training, recovery, schedule replay and archive verification. [Per-student outcomes](report/split_students.csv), [checkpoint counts](report/split_checkpoints.csv), [partition means](report/split_means.csv), [bucket effects](report/split_buckets.csv) and [design results](report/split_design.csv) can be inspected without a browser.

### What 031 sees

For each bucket, [teacher 031](configs/design/031.json) uses up to 64 completed training flights. With `w` wins in `n` flights, its smoothed success estimate is `p = (w + 8) / (n + 16)`. Its weight is `prior × exp(8 × (0.5 − p))`. Priors are equal until step 8,000. After that B5 has prior 1.5 and each other bucket has prior 1. The sampling probability is `0.02 + 0.90 × weight / sum(weights)`. All methods keep the same reward, step budget, student exploration and learning rates. The teacher sees no Q values, evaluation outcomes or solver advice.

## Earlier single-partition study · 007

The original progress teacher learned faster than fixed stages, but failed to establish an advantage over uniform sampling. The results below use the original partition and study protocol. They remain separate from the new confirmation study.

[![A real checkpoint flight at step five, with telemetry, lesson history and early and late policies](docs/flight-en.png)](report/index.html?lang=en)

### Original lab

Download the project and open [report/index.html](report/index.html) locally. The page includes its scripts, data and vector graphics. Switch to English with the **EN** button. There is no server or external font. Playback starts once unless reduced motion is enabled.

For an offline example, use Python 3.10 or newer with the standard library. On Windows, `.\run.cmd demo` also looks for a local virtual environment or Anaconda before falling back to the Python launcher.

```sh
python run.py demo
python run.py smoke
python -m unittest discover -v
python run.py experiment --minutes 20 --resume
python run.py report
```

The full report rebuild has one 40-minute allowance shared across all studies. Override it with `--minutes`. On a pause, follow the printed command, for example `python run.py report --from-study practice --minutes 20`. It retries R and then builds the choice inspector, Z and the combined LH and W page. Earlier reports are left untouched. Use this shortcut only when those earlier reports are already complete and the inputs have not changed. Omit `--from-study` for a full rebuild from saved observations.

The demo trains for 2,400 steps. From height 4, velocity −1 and fuel 9, it applies thrust 1, 0, 2 and lands at −1 with 6 fuel left. Its small development count is per task. The benchmark weights buckets equally.

Try the [low-fuel replay](report/index.html?lang=en&task=low&teacher=progress&seed=503&step=6000). The same student lands at training step 2,000, crashes at 6,000 and lands again at 40,000. Use the checkpoint slider or the early and late buttons. The flight controls move through individual actions. Focus the scene for Space and the arrow keys. The recorded lesson includes exploration. The checkpoint replay uses the saved greedy policy. The reason panel reconstructs the last completed draw of that exact training start before the selected checkpoint.

### Original measurements

<!-- measured-begin -->
Each of 16 paired seeds trained a separate student per teacher for 40,000 interactions. Training includes exploratory actions. The other columns use 355 held-out starts and equal bucket weights. Values after ± are sample standard deviations across seeds.

|Teacher|Train %|Area|End %|B5 %|Worst %|Drop, pp|To 80%|
|---|---:|---:|---:|---:|---:|---:|---:|
|Uniform buckets|48.56|**0.8714 ± 0.0089**|96.52 ± 1.36|84.46|84.41|0.44|10,625|
|Fixed|46.50|0.7440 ± 0.0119|95.46 ± 1.44|79.11|79.11|0.39|22,500|
|Rolling|49.28|0.6950 ± 0.0167|94.96 ± 1.85|80.18|80.18|0.32|30,250|
|Progress|48.46|0.8628 ± 0.0163|96.04 ± 2.40|84.29|84.23|0.55|11,250|
|Rolling + preview|49.15|0.7796 ± 0.0131|94.81 ± 2.23|81.07|81.07|0.74|19,250|
|Progress + errors|47.64|0.8689 ± 0.0143|96.55 ± 1.07|85.36|85.36|0.54|11,000|
|Gain only|48.60|0.8639 ± 0.0133|95.61 ± 1.53|80.18|80.18|0.81|10,625|
|Mid-range|48.14|0.8570 ± 0.0116|95.59 ± 1.15|81.43|81.43|0.38|10,750|
|No uniform review|48.59|0.8697 ± 0.0147|**96.57 ± 0.83**|84.82|84.82|0.18|10,875|
|Uniform tasks|51.51|0.8568 ± 0.0121|95.10 ± 0.90|78.93|78.93|0.55|11,000|

**Uniform buckets** had the largest mean area. **No uniform review** had the highest end mean. **Gain only** showed the largest mean peak-to-end bucket drop. These are descriptive ranks. All 160 main students reached the goal.

The primary comparison uses paired 95% bootstrap intervals. End differences are in percentage points.

|Difference|Area|End, pp|
|---|---:|---:|
|Progress − Uniform buckets|−0.0086 [−0.0169, −0.0003]|−0.48 [−1.85, +0.75]|
|Progress − Fixed|+0.1188 [+0.1082, +0.1288]|+0.58 [−0.94, +1.98]|
|Rolling + preview − Rolling|+0.0846 [+0.0737, +0.0959]|−0.15 [−1.30, +0.97]|

**Exploratory breakdown.** Progress had higher area than bucket-uniform on 7 of 16 seeds. Leaving out one pair at a time gave means from −0.0101 to −0.0064. B4 and B5 accounted for 81.2% of the overall area gap under equal weighting. This describes where the gap appeared. All pairs remain in the study.

Rolling first sampled the fuel-tight bucket at step 28,451 on average. A 20% preview mixture moved that to 156 and improved area on 16/16 seeds. Its end advantage remains unresolved.

**Representation sensitivity.** With partial pooling, uniform sampling reached area 0.9384 and end success 98.57%. The paired area change was +0.0671 [+0.0625, +0.0717]. On the most frequently failed original start `(4, 1, 2)`, the four core teachers pooled across seeds went from 0/64 to 63/64 successful landings.

**Higher launches.** In the bucket-uniform group, an average of 314.1 of the 355 held-out triples appeared as intermediate training states. At heights 17–20, success dropped to 77.90%. Partial sharing scored 80.42% on those launches, a paired change of +2.51 [+0.90, +4.26] percentage points.

**Intervention.** Immediate B1 declines occurred in 0/160 matched hard blocks. In a separate exploratory check on development probes, pooling all fuel levels ≥2 produced 23/32 declines, a mean drop of 7.77 points, and 4 unconfirmed recoveries by step 6,000 after release.
<!-- measured-end -->

[Per-seed scores](report/seeds.csv) · [Learning curves](report/curves.csv) · [Lesson counts](report/sampling.csv) · [Bucket differences](report/paired_areas.csv) · [Recovery](report/recovery.csv) · [Diagnostics](report/diagnostics.json)

Open [Training](report/index.html?lang=en#learning) and expand the area differences below the table. Select a seed to see its five bucket differences. Under **Partial sharing**, the first comparison shows how changing the fuel encoder affects the same teacher.

The hard block used 256 matching B5 starts from step 20,000 in a separate run. The regular and intervention Q tables match exactly at onset. B1 is checked every 500 steps after release. Two consecutive readings at or above the pre-block rate confirm recovery. When accuracy never fell, the 500-step minimum measures retention. The [exploratory follow-up](docs/stress.md) uses a different encoder from partial sharing.

## The landing problem

The integer state is `(height, velocity, fuel)`. Up is positive. Choose any integer thrust in `0..min(2, fuel)`. Spend that much fuel, update velocity with `v' = v + a − 1`, then height with `h' = h + v'`. A first crossing of ground ends the flight and clips height to zero. Velocity ≥ −1 earns +1. Faster impact, exceeding height 40 or timing out at 24 steps earns −1. Contact is checked before timeout. All other rewards are zero. These are teaching units, unsuitable for flight control.

A cached finite-horizon search computes the least feasible fuel for task generation. It never supplies an action, value or demonstration to the student. The grid spans heights 1–16, velocities −4 through +1 and fuel 0–24. There are 1,782 feasible starts among 2,400. The margin is fuel minus the required minimum. The original boundaries remain fixed. Within each type, the split uses seed 36209.

|Type|Margin|Train|Development|Held out|
|---|---:|---:|---:|---:|
|B1|≥14|322|107|107|
|B2|9–13|267|89|89|
|B3|5–8|214|71|71|
|B4|2–4|161|53|53|
|B5|0–1|108|35|35|

The margin types were not strictly ordered by [development success](docs/development.md). B5 is fuel-tight. The worst column takes the lowest final bucket rate within each seed. The three initial-state lists are disjoint. Some held-out triples occur during training flights. Claims apply to **unseen initial conditions**. A separate height shift evaluates 415 feasible starts at heights 17–20 using the same physics.

Examples in the page include [hard braking](report/index.html?lang=en&task=brake) from `(6, −4, 6)`, [low fuel](report/index.html?lang=en&task=low) from `(9, −1, 6)` and [gentle descent](report/index.html?lang=en&task=gentle) from `(9, −1, 20)`. The opening flight uses `(16, +1, 12)`.

## Student and teachers

All methods use a fresh tabular Q learner per seed and condition. The original state key keeps exact height and velocity, plus `min(6, fuel // 3)`. It omits time remaining. Two fuel levels may thus share a value despite different legal actions or chances of success. The mask always uses actual fuel. Partial sharing separates 0, 1 and 2, keeps 3–5 and 6–8, and pools ≥9.

Q values start at zero. Learning rate is 0.18 and discount is 0.97. Exploration decreases linearly from 0.80 to 0.05 on the environment-step clock. Greedy ties conserve fuel. Terminal targets never bootstrap. A budget cut still uses the observed transition, but the incomplete lesson does not enter teacher success windows. No reward shaping or teacher probes are used.

- **Uniform** gives each bucket probability 1/5. The task-uniform control weights buckets by training pool size. Both draw uniformly inside a bucket.
- **Fixed** uses five equal step ranges, deciding at episode start. **Rolling** promotes at 75% and retreats at 35% over 24 completed lessons in the active bucket. Its window resets on a move. **Preview** mixes 20% uniform draws into rolling. Off-bucket lessons teach the student without changing the gate.
- **Progress** rotates through 24 lessons per bucket, then draws uniformly until every bucket has two non-overlapping 24-lesson windows. With success change `d = recent − earlier`, weights are `0.02 + max(d,0) + 0.8 max(−d,0)`. Normalize and mix 10% uniform review. The minimum probability is then 2% per bucket.
- **Gain only** removes the negative-change term. **Mid-range** replaces the positive-gain statistic with `4p(1−p)` for recent success `p`. **No uniform review** removes only the 10% mixture. **Progress + errors** adds `0.5(1−p)` to the original score. The [development log](docs/development.md) retains negative results.

Each seed gives independent RNG streams to the student, the teacher, each bucket's task draws and the controlled block. Evaluation is deterministic and consumes no training randomness. Checks occur at step 0 and every 2,000 steps. Area integrates the equal-bucket success curve by trapezoids and divides by the budget. Forgetting averages the drop from each bucket's historical peak to its current rate. The target requires three consecutive macro rates ≥80%. The confirmation step is reported, and unconfirmed runs count as 40,000. Intervals use 5,000 resamples of **paired training seeds** and one fixed task split. Secondary rankings are descriptive.

## Add a teacher

Add the following to [autocurriculum/teachers.py](autocurriculum/teachers.py) after the registry. Decisions depend only on past completed training outcomes and the clock.

```python
class AdvanceOnWin(Teacher):
    def __init__(self, sizes, options):
        super().__init__(sizes, options)
        self.current = 0

    def plan(self, step, budget):
        return Decision(one_hot(self.current, self.n), "advance_win")

    def record(self, bucket, won):
        if won:
            self.current = (bucket + 1) % self.n


REGISTRY["advance_win"] = AdvanceOnWin
```

Copy [configs/pilot.json](configs/pilot.json) to `configs/custom.json` and append `"advance_win"` to `methods`. Try this in a separate copy with a new run ID. The development summary supports custom teachers. Rebuilding the registered interactive report checks that the original training source still matches the lock.

```sh
python run.py experiment --run 603 --config configs/custom.json --minutes 5 --resume
python run.py analyze --run 603
```

## Reproduction and limits

The checked-in studies are complete. Resume verifies and reuses committed work. To train from scratch, use the [run recipes and data dictionary](docs/records.md). The [lock](runs/009/lock.json) precedes [offline scoring](runs/009/scores.json). Rebuilding the report reads saved bits and actions. It never repeats held-out rollouts.

```sh
python run.py export --run 009 --job base-progress-503 --file exports/progress.json
python run.py replay --run 009 --file exports/progress.json
python run.py audit --run 009
python tools/sync_readmes.py
```

Exports preserve the ordered tasks. Replay bypasses teacher selection, uses the same student seed and checks every action, outcome and lossless Q snapshot. Choose a fresh export filename. The batch runner uses one CPU thread, atomic files and a process lock. Create an empty `STOP_REQUESTED` file at project root to pause between batches. The runner leaves it in place. After removing it, repeat the same command with `--resume`.

The data are entirely synthetic. A deterministic, one-dimensional toy cannot represent lateral control, stochastic sensors or real vehicles. The [MIT license](LICENSE) covers the project. See [changes](CHANGELOG.md) and [numbered snapshots](versions/).
