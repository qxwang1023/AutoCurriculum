# 034 · Does a live curriculum still help from higher starts?

[中文](altitude-status.zh-CN.md) · [Registration](altitude-protocol.md) · [Launch audit](altitude-origins.md) · [Previous comparison](replication-results.md) · [Reproduction](altitude-records.md)

**The original advantage remains unconfirmed at heights 21–24.** The same NH students landed under all six priorities on **15.848536%** of starts with the live course and **14.955649%** with a peer's course. The live lead was **0.892887 percentage points**. The paired 95% interval ran from −0.200295 to +1.957652 points, and live led in 21 of 36 splits. Even the higher rate leaves over 84% of the equally bucket-weighted student–start positions short of six successful landings.

Only the starting distribution changed. We kept teacher 1127, fuel grouping 089, student identities, reciprocal assignments and both policies at step 40,000 from 033. Each student flew each start to termination once per priority on each course. The six priorities 012, 021, 102, 120, 201 and 210 govern legal choices when the best actions tie or the table row is absent. **A position passes only if all six flights land softly.** Each course has 720 × 394 = 283,680 positions. Average within buckets first, then equally across the five buckets, students and splits.

## Original tasks and the high-start comparison

| Tasks and students | Live | Peer | Gap (pp) | 95% interval (pp) | Wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| 032 SH original | 99.621518% | 99.482105% | +0.139413 | [+0.082540, +0.200779] | 27 / 2 / 7 |
| 033 NH original | 99.604343% | 99.361291% | +0.243052 | [+0.185100, +0.300494] | 33 / 1 / 2 |
| 034 NH high, primary | 15.848536% | 14.955649% | +0.892887 | [−0.200295, +1.957652] | 21 / 0 / 15 |

Only NH high is confirmatory. Each split contains 20 students swapping schedules in pairs. Each of 64,000 bootstrap draws sampled 36 whole splits with replacement, retaining both courses and all students within a split. The seed was `2612281149`. Exact integer differences determined the signs. Practice matched, but the interval extended below zero and live fell short of the required 27 wins. The data allow small differences in either direction and do not establish equivalence.

**Diagnostics remain incomplete.** The three-band NH reconstruction stopped after 19 of 36 in-memory split checks and 30,880,000 logged replay steps. No complete panel was written. The actual first irreversible actions remain unreported. The separate SH high-start check has not started. The six tables, scored page and 034 source archive remain pending.

## Five fuel margins

The [fixed grid](../configs/altitude-grid.json) crosses integer heights 21–24 with initial velocities −4 to 1 and fuel 0–24. The original dynamics, 24-tick deadline and ceiling of 40 remain in force. The minimum-fuel recursion and an independent reverse search agree on every start. Of 600, 206 are infeasible. The feasible counts by bucket are **58, 120, 96, 72 and 48**. Each bucket receives a fifth of the weight.

The [historical inventory](../configs/altitude-history.json) found none of the 394 starts on the reviewed initial exercise lists. Eighteen coordinates appeared as cutoffs in other fuel representations. They stay in B5 with an omission check still pending. Even allowing every legal action from all 1,782 original tasks, [116 exact states](altitude-support.md) could never be practice decision points. Other fuel values can still reach the same table rows. Actual exposure requires the student's own practice history.

All 1,780 distinct NH holdouts occurred in SH. Earlier work also used the 415 starts at heights 17–20. The transfer question concerns the initial distribution at 21–24.

| Bucket | Starts | Live passes | Peer passes | Positions | Contribution, pp | Gap without bucket, pp |
|---|---:|---:|---:|---:|---:|---:|
| B1 | 58 | 9030 | 8579 | 41760 | +0.215996 | +0.846113 |
| B2 | 120 | 15785 | 15005 | 86400 | +0.180556 | +0.890414 |
| B3 | 96 | 12577 | 11937 | 69120 | +0.185185 | +0.884627 |
| B4 | 72 | 7801 | 7290 | 51840 | +0.197145 | +0.869677 |
| B5 | 48 | 2110 | 1913 | 34560 | +0.114005 | +0.973602 |

Every high-start bucket has a positive average gap. B5 contributes **+0.114005 points**. Dropping B5 and equally weighting the other four yields **+0.973602 points**. At the original heights, B5 contributed **+0.235714 points** and the other four alone yielded **+0.009172 points**. The bucket means conceal substantial variation across splits. Live trailed by 6.990541 points in NH15 and led by 7.835489 in NH09. Leaving out one split at a time gives means from +0.694527 to +1.118127 points. The omission checks leave the registered decision unchanged.

## The first mistake can precede the crash

From `(height 24, velocity −4, fuel 10)` the sequence `1 0 1 2 2 2 2` lands softly in seven ticks. All three initial thrusts are affordable.

| First thrust | New height, velocity, fuel | Minimum fuel needed in the remaining 23 ticks | Still feasible? |
|---:|---|---:|---|
| 0 | (19, −5, 10) | 10 | Yes |
| 1 | (20, −4, 9) | 9 | Yes |
| 2 | (21, −3, 8) | 9 | No, short by one |

Taking thrust 1 twice reaches (16, −4, 8) with a minimum requirement of 9. This moves the first irreversible action to tick two. The example uses hand-selected actions. In an evaluation the policy finishes the flight before the reader checks feasibility along the recorded path. The solver has no role in action selection.

Across the high grid, [16 starts require thrust 0 and 22 permit 0 or 1](altitude-duration.md) on the first tick. Of those 38, two are in B4 and 36 in B5. With equal bucket weights the first-tick loss rate cannot exceed $(2/72+36/48)/5=7/45$, about **15.555556%**. The earliest possible loss for the remaining starts falls between ticks 2 and 5. Deduplicating by remaining time, state and thrust yields 88,680 legal edges from viable prefixes. Of those, 18,579 cross the boundary. Their frequency under a learned policy is unknown.

## What the replay establishes

The [plan](../runs/1151/plan.bin) fixes the [program](../configs/altitude-program.json) and its [inputs](../configs/altitude-inputs.json). A reference implementation independently recovered all 360 reciprocal pairs, in order, without evaluating a launch. For every split, the training transcript, policy commitment and six unrounded matching statistics agreed with 1150. The pooled calculation also agreed. We [committed the practice receipt separately](https://github.com/qxwang1023/AutoCurriculum/commit/caa23fd269dc21699cb58f66fdea314569549276) before reconstructing any held-out flights.

| Practice measure | Requirement | Pooled | Least favorable split value | Split |
|---|---:|---:|---:|---|
| `draw_tv` | ≤ 0.030 | 0.00224585 | 0.00572421 | NH13 |
| `draw_gap` | ≤ 0.015 | 0.00020751 | 0.00055110 | NH09 |
| `step_tv` | ≤ 0.030 | 0.00260802 | 0.00851250 | NH30 |
| `step_gap` | ≤ 0.015 | 0.00078753 | 0.00297375 | NH07 |
| `overlap` | ≥ 0.970 | 0.99055237 | 0.98605327 | NH13 |
| `task_tv` | ≤ 0.030 | 0.00708767 | 0.00985795 | NH13 |

`draw` weights assigned launches and `step` weights paid steps. The two `tv` values average total variation over 20 windows. Each `gap` is the largest full-course bucket-share difference. `overlap` averages the shorter-to-longer course length ratio. `task_tv` compares the distributions of task identities. See the [original controls](replication-results.md). Only the display rounds the values.

## From receipts to estimates

The history check passed on the [six original blocks](https://github.com/qxwang1023/AutoCurriculum/commit/37029e3678575ba308ceb2ffd6a453eada81c7e8) before higher starts were scored. The [nine high blocks and index](https://github.com/qxwang1023/AutoCurriculum/commit/edc2f8dfeb712823cf3230568be47c21c58a764a) were committed before the [separate closure](https://github.com/qxwang1023/AutoCurriculum/commit/fc65efd2f4f9cdb5176a8472c159a86f1190739f). The estimates were read only after the history audit. Integer and rational implementations gave identical canonical results, including all 36 split rows, the resample index and sum digests, and the decision.

| Replay stage | Deterministic steps | Original rule flights | Primary high flights | Local seconds |
|---|---:|---:|---:|---:|
| Original V01 | 9,600,000 | 28,627,200 | 0 | 2,088.2 |
| Original V02–06 | 48,000,000 | 143,136,000 | 0 | 5,777.1 |
| Scoring H01–09 | 57,600,000 | 171,763,200 | 3,404,160 | 3,940.8 |

The H pass checked 355 original tasks, 21 frames and 16 rules within each split before extracting the final policy. It executed 32,449,529 high-start actions. V02–06 and H01–09 together used 3,167 batches. The longest took 85.664 seconds and the peak process working set was 72,966,144 bytes. Replays added **zero paid study steps** and no independent observations.

The first practice attempt reached its 180-minute limit after 28 complete splits and eight more pairs. It logged 46,080,000 completed steps and produced no receipt. The second attempt restarted from NH01 with a 240-minute allowance and finished in **12,666.9 seconds** on one shared CPU thread. It replayed 57,600,000 steps over 471 guarded batches. The longest batch took 64.943 seconds. Process peak working set was 71,217,152 bytes. Earlier partial work does not enter the sample.

A split has at most 2,400 successes per bucket and course. The 360 big-endian unsigned 16-bit counts occupy 720 bytes. With commitments, index and prerequisites, the [18 files](../runs/1151) occupy 1,596 bytes. Allowing 1,884 bytes for the records and two write reserves leaves 123 bytes under the four-digit run limit. A full clone can check the receipts and reconstruct the observations. Timings, memory peaks and interrupted progress come from local logs.

The primary weighted numerators are 23,826,055 and 22,483,725 over 150,336,000. The 36 split rows can be regenerated from the [closure](../configs/altitude-closure.json) and receipts using the [independent reader](../tools/altitude_endpoint.py).

Run these commands individually in the repository root. See [reproduction notes](altitude-records.md) for the longer checks.

~~~sh
python -S -B tools/altitude_binding.py audit
python -S -B run.py altitude summary
python -S -B tools/altitude_endpoint.py
~~~
