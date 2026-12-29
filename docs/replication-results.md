# 033 · Do new students reproduce the six-order gain?

[中文](replication-results.zh-CN.md) · [Offline replay](../report/replication.html#lang=en) · [Registered design](replication-protocol.md) · [Reading the tables](replication-tables.md) · [Validation](replication-validation.md)

**Yes, on the original task population.** With 720 new students and 40,000 practice steps each, the live course increased the weighted six-order success rate by **0.243052 percentage points**. At the registered bucket weights, that is about 2.43 more successful student–launch combinations per 1,000. Both rates exceed 99%. This is a small average gain. Some students did worse.

| Panel | Live | Peer | Gap in points | Nominal 95% interval | Split wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| 032 · SH | 99.621518% | 99.482105% | +0.139413 | [+0.082540, +0.200779] | 27 / 2 / 7 |
| 033 · NH | 99.604343% | 99.361291% | +0.243052 | [+0.185100, +0.300494] | 33 / 1 / 2 |

**The decision rule was fixed before practice.** The [1127 teacher](../configs/support/1127.json) and reciprocal peer course used the same student seed and [fuel grouping 089](../configs/practice/089.json). There was one primary contrast at 40,000 steps. Practice matched. The lower interval endpoint was +0.185100, strictly above zero. Live won 33 of 36 splits, clearing the required 27. We estimated each panel separately. Both arm rates were slightly lower on NH, with a larger decrease for peer. The larger gap does not show that the unchanged teacher improved.

## What counts as success?

Reset the vehicle to the same launch for each of six priorities, 012, 021, 102, 120, 201 and 210. The digits name three thrust levels. At every decision take the first affordable action in that priority with the highest learned value. At an unseen row, all affordable actions qualify. Keep the priority fixed throughout the flight. Count one success only when all six flights land softly. A missing observation stops the calculation.

The two arms share all 355 launches for each student. Average within each bucket. Then give equal weight to the five buckets, the 20 students and the 36 splits in turn. B1's 107 launches and B5's 35 launches each receive one fifth of the weight. The first four numerical columns count positions. The last two show their signed contributions to the weighted gap in percentage points.

| Panel | Both pass | Live alone | Peer alone | Neither passes | Live alone, points | Peer alone, points |
|---|---:|---:|---:|---:|---:|---:|
| SH | 254,697 | 366 | 190 | 347 | +0.286433 | -0.147020 |
| NH | 254,497 | 507 | 196 | 400 | +0.393756 | -0.150704 |

The [roster](../configs/replication-roster.json) was frozen before formal practice. In each split, ten adjacent student pairs supplied each other with the order of tasks from live practice. Each of 64,000 bootstrap draws sampled 36 complete splits with replacement. Students, reciprocal links and shared launches stayed together. Sorting the exact integer sums gave ranks 1,600 and 62,401, counting from one, without interpolation. The interval approximates uncertainty under split resampling. The 255,600 positions are dependent.

## Where peer did better

Across [all 36 splits](../report/replication_splits.csv), peer won twice and one split tied. Each sequence below gives the live-minus-peer number of successes from B1 through B5. The decision uses the registered weights and exact zero for ties.

| Split | Net counts by bucket | Live | Peer | Gap in points | Student wins / ties / losses |
|---|---|---:|---:|---:|---:|
| NH25 | 0 / 0 / 0 / 0 / 0 | 99.857143% | 99.857143% | 0.000000 | 4 / 12 / 4 |
| NH28 | 0 / 0 / 0 / 0 / -1 | 99.857143% | 99.885714% | -0.028571 | 2 / 15 / 3 |
| NH34 | 0 / 0 / 0 / 0 / -4 | 99.571429% | 99.685714% | -0.114286 | 5 / 6 / 9 |

The last bucket accounts for both losses. Within a split, B5 has 20 × 35 positions and one fifth of the weight. One fewer success changes the rate by 1/3,500, or 0.028571 percentage points. Live had one fewer success on [NH28](../report/replication.html#lang=en&split=NH28&to=splits) and four fewer on [NH34](../report/replication.html#lang=en&split=NH34&to=splits). [NH25](../report/replication.html#lang=en&split=NH25&to=splits) tied in every bucket, though four students did better on each side.

Individual student wins, ties and losses were 242, 368 and 110 in 032 and 329, 283 and 108 in 033. [Inspect a pair](../report/replication.html#lang=en&split=NH34&pair=1&to=pairs) to see its two students, their outcomes and what changes when both are omitted.

### Two flights by one student

**[Live lands six times, peer twice](../report/replication.html#lang=en&case=live_only&to=replay).** Follow student `5791338638` from (2, 1, 2) in NH01 with priority 102. Live uses `0 → 0 → 1` and lands on the third step at velocity −1. Peer has no learned row for the launch. Priority 102 selects thrust 1 and moves to (3, 1, 1). From there no sequence of legal actions can land softly. The flight hits the ground on step six at velocity −3.

**[The same launch favors peer for a different student](../report/replication.html#lang=en&case=peer_only&to=replay).** Peer lands with `0 → 0 → 1` under all six orders for student `5953302547`. For live, all three actions tie at launch. Priority 012 selects 0 and the flight lands. Priority 102 selects 1 and the flight crashes on step five at velocity −2. In both examples the weaker arm lands only under 012 and 021.

**[A crash without ties](../report/replication.html#lang=en&case=unique_failure&to=replay).** Student `6079145969` in NH02 starts at (10, −2, 6). Peer has one best choice at every step. All six orders follow `2 → 0 → 0 → 2 → 1`, hitting the ground with one unit of fuel left at velocity −2. Only thrusts 0 and 1 at launch keep a soft landing possible. Live starts with 1, uses thrust 2 on each of the last two steps, and lands at velocity −1.

The [selection rule](replication-protocol.md) prefers a slot where both arms land with the usual 012 priority, and a different order separates them. Remaining ties follow roster and launch order. The replays show how individual differences arise. Frequency and contribution estimates use the full panel.

### How often did changing priority help?

Each row counts all final NH positions that missed at least one landing, out of 255,600. A position can count in both rows. Only the first column has a successful order. In the next three, all six orders failed. They took different paths, took the same path with a unique best action at every step, or took the same path with at least one missing value row where zero fuel forced zero thrust. These are unweighted counts.

| Arm | Some land | Different paths | Same, unique best | Same, forced at empty row | Total misses |
|---|---:|---:|---:|---:|---:|
| live | 538 | 33 | 25 | 0 | 596 |
| peer | 599 | 215 | 93 | 0 | 907 |

In the live arm, 58 positions failed under every fixed order, compared with 308 in the peer arm. In 25 and 93 of those positions, respectively, the best action was unique throughout. No change to the tie rule could alter those flights with the same frozen policy. The row totals count both arms separately. They are different from the net contributions of the positions where only one arm passed.

<details>
<summary>When did a soft landing become impossible?</summary>

This [supplement](../configs/replication-decisions.json) was specified during scoring, before examining the new results. At each position where one arm passed all six, examine every losing priority in the other arm. Compare the flights using the same priority. Find the first thrust that eliminates every possible soft landing. Physical recovery allows any legal future moves. Actual flights keep the frozen policy.

Divide each position's weight equally among its failing priorities. A peer failure counts positively and a live failure counts negatively. The columns partition the gap in points by the state of the value table at that irreversible decision. A tie is recoverable if another maximizing action still leaves a possible soft landing.

| Panel | Unseen | Unique best | Recoverable tie | No recovery among ties | Total |
|---|---:|---:|---:|---:|---:|
| SH | -0.006349 | +0.150794 | -0.005031 | 0.000000 | +0.139413 |
| NH | +0.015973 | +0.197619 | +0.029460 | 0.000000 | +0.243052 |

Across the 703 NH slots where only one course passed all six, the largest net contribution came from decisions with a unique highest value at the first irreversible step. This criterion is weaker than requiring a unique best action on every step. A missing row or a tie earlier in the flight may still have led to that state. This column alone cannot tell us whether another priority would have helped.

[SH counts](replication-decisions-sh.json) · [NH counts](replication-decisions-nh.json) · [Checking thrust and fuel](replication-records.md)

</details>

## How closely did practice match?

The live teacher updates the curriculum using completed practice episodes. The peer student receives the partner's task indices and chooses its own actions. Each environment interaction costs one step, even in an unfinished final episode. The 28,800,000 live steps produced all donated schedules. The peer students used another 28,800,000 steps. There were no extra donors or held-out scores used to adjust the lessons.

| Check | Required | Full panel | Least favorable split value | First such split |
|---|---:|---:|---:|---|
| draw_tv | ≤ 0.030 | 0.00224585 | 0.00572421 | NH13 |
| draw_gap | ≤ 0.015 | 0.00020751 | 0.00055110 | NH09 |
| step_tv | ≤ 0.030 | 0.00260802 | 0.00851250 | NH30 |
| step_gap | ≤ 0.015 | 0.00078753 | 0.00297375 | NH07 |
| overlap | ≥ 0.970 | 0.99055237 | 0.98605327 | NH13 |
| task_tv | ≤ 0.030 | 0.00708767 | 0.00985795 | NH13 |

`draw` counts assigned launches and `step` counts paid interactions. `tv` averages total variation over 20 windows. `gap` is the largest absolute difference in a bucket's share of the full course. `overlap` averages the shorter course length divided by the longer. `task_tv` compares empirical task distributions. The panel and every split passed. A recipient who used up the donated tape repeated its last 256 draws under the original rule. Repeats accounted for 174,054 of the 28,800,000 paid peer steps and involved 466 students. For 80 students neither they nor their partner needed a repeat. Within those 80, only live passed all six orders in 52 slots and only peer did in 26. These raw counts cannot identify an effect of repeating the tail.

## New assignments from a fixed pool

Each held-out list was disjoint from its own practice list. The 12,780 entries on 36 new lists contained 1,780 distinct physical starts. Every one appeared on a previous SH held-out list somewhere. The [enrollment audit](replication-enrollment.md) covers overlap across all roles. Student seeds and complete assignments were new. Inference stays within this environment and task pool.

| Bucket | Starts per student | Live successes | Peer successes | Positions per arm | Within-bucket gap | Contribution in points |
|---|---:|---:|---:|---:|---:|---:|
| B1 | 107 | 77,040 | 77,040 | 77,040 | 0.000000 | 0.000000 |
| B2 | 89 | 64,080 | 64,080 | 64,080 | 0.000000 | 0.000000 |
| B3 | 71 | 51,120 | 51,120 | 51,120 | 0.000000 | 0.000000 |
| B4 | 53 | 37,873 | 37,859 | 38,160 | +0.036688 | +0.007338 |
| B5 | 35 | 24,891 | 24,594 | 25,200 | +1.178571 | +0.235714 |

**B5 accounts for nearly the entire gain.** Both courses passed every position in the first three buckets. Live had 14 more successes in B4 and 297 more in B5. After weighting, B5 contributed about 97% of the gap. The raw advantage across both buckets was 311 positions. Dividing that by 255,600 would give more weight to buckets with more launches and would change the question.

Each row in this [planned check](replication-diagnostics.md) omits one whole bucket. The remaining four each receive one quarter of the weight. All NH students and splits stay in the analysis at 40,000 steps.

| Omitted bucket | Four-bucket gap in points | Split wins / ties / losses |
|---|---:|---:|
| B1 | +0.303815 | 33 / 1 / 2 |
| B2 | +0.303815 | 33 / 1 / 2 |
| B3 | +0.303815 | 33 / 1 / 2 |
| B4 | +0.294643 | 33 / 1 / 2 |
| B5 | +0.009172 | 10 / 25 / 1 |

Only omitting B5 changes the win count. Live still leads by 0.009172 points, but 25 splits now tie. With B5 retained and B4 omitted, the original 33 wins remain. This describes how the result depends on which starts we score. The students trained on exactly the same courses in every row. [Inspect the contributions and omissions offline](../report/replication.html#lang=en&to=buckets).

<details>
<summary>Why did the gaps differ between panels?</summary>

First, add up signed contributions within each physical start in SH. Keep those positive, negative and zero groups fixed, then see how often their signs agree in NH. All signs refer to live minus peer. The last two columns give contributions to each panel's gap in percentage points.

| SH sign | SH starts | NH starts | NH positive / zero / negative | SH contribution | NH contribution |
|---|---:|---:|---:|---:|---:|
| positive | 32 | 32 | 24 / 8 / 0 | +0.170081 | +0.213717 |
| negative | 9 | 9 | 6 / 0 / 3 | -0.030668 | +0.020875 |
| zero | 1,741 | 1,739 | 7 / 1732 / 0 | 0.000000 | +0.008461 |

Each start contributes its weight times its mean gap. For shared starts, multiply the change in weight by the midpoint of the two gaps. Separately multiply the change in the gap by the midpoint of the two weights. These terms sum exactly to the change in that start's contribution. The two SH-only starts have a separate entry. No NH outcome is imputed for them.

| Contrast | Change in frequency | Change in performance at shared starts | Unshared starts | Overall change in points |
|---|---:|---:|---:|---:|
| NH − SH | +0.068581 | +0.035058 | 0.000000 | +0.103639 |

Of the 32 coordinates with a positive net contribution in SH, 24 stayed positive in NH and eight contributed zero. Of the nine negative ones, six turned positive and three stayed negative. Changes in how often each launch appeared cannot fully explain the difference between samples. This [decomposition](replication-diagnostics.md) accounts for the difference between two sample estimates. Students, practice lists and held-out assignments all changed together, so we cannot attribute this difference to any one of them.

</details>

A held-out start can occur during another practice flight. The [exposure table](../report/replication_exposure.csv) distinguishes a decision at that exact state, use of the same fuel row through another state, and a never-allocated row in each arm. Among the 198,138 slots where both arms had visited the exact state, 258 passed all six only with live and 153 only with peer. Among 34,003 where both had used the row only through another state, those counts were 138 and 11. The holdout rule excludes assigned practice launches. A flight can still reach the same state partway through. These groups are known only after practice. They cannot tell us what a different schedule would have caused.

## How long did success last?

There were 21 checkpoints, every 2,000 steps. J requires all six successes now. S also requires them at every later checkpoint. Both keep never-successful positions in the denominator. Each area averages adjacent readings and then averages the 20 segments. This measures the observed grid. Changes between observations are unknown. Gaps below use percentage points.

| Panel · steps or area | Live | Peer | Gap | Split wins / ties / losses |
|---|---:|---:|---:|---:|
| SH · 6,000 | 96.399935% | 96.366637% | +0.033297 | 20 / 0 / 16 |
| SH · 40,000 | 99.621518% | 99.482105% | +0.139413 | 27 / 2 / 7 |
| SH · J | 95.608756% | 95.269047% | +0.339709 | 36 / 0 / 0 |
| SH · S | 95.452467% | 95.099143% | +0.353324 | 36 / 0 / 0 |
| NH · 6,000 | 96.236282% | 96.090900% | +0.145383 | 24 / 0 / 12 |
| NH · 40,000 | 99.604343% | 99.361291% | +0.243052 | 33 / 1 / 2 |
| NH · J | 95.529055% | 95.189026% | +0.340029 | 36 / 0 / 0 |
| NH · S | 95.371178% | 95.014508% | +0.356670 | 35 / 0 / 1 |

Live had a larger area of sustained success in 35 splits when measured backward from the final frame. The exception was NH20, where live still led at the final frame itself. The [frame table](../report/replication_curves.csv) gives the rates used for both areas. Consecutive successes at checkpoints do not establish success on every intervening step.

<details>
<summary>How much does drawing 64,000 samples affect the endpoints?</summary>

J here is the final gap. S measures the sustained-success area. The first column of numbers uses the recorded 64,000 draws. For comparison, count all 36<sup>36</sup> ordered ways of drawing whole splits with replacement. Find the first gap whose cumulative share reaches each percentile. All values are percentage points. A single value is an exact quantile rounded for display. Brackets in either of the last two columns enclose a single quantile when the calculation uses a coarser grid. Their edges round outward.

| Panel · measure | 64,000 draws | 2.5th percentile | 97.5th percentile |
|---|---:|---:|---:|
| SH · J | [+0.082540, +0.200779] | +0.082270 | +0.201033 |
| SH · S | [+0.307468, +0.400540] | [+0.307165, +0.307306] | [+0.400334, +0.400475] |
| NH · J | [+0.185100, +0.300494] | +0.185385 | +0.300958 |
| NH · S | [+0.291139, +0.422741] | [+0.290782, +0.290966] | [+0.422569, +0.422753] |

For the win rule alone, each draw picks a favorable split with the observed frequency. Count how many of the ordered samples reach 27 wins, counting a repeated split every time it is drawn.

| Panel | Observed wins | Ordered samples with at least 27 wins |
|---|---:|---:|
| SH | 27 / 36 | 58.831847% |
| NH | 33 / 36 | 99.945994% |

This calculation holds the observed panel fixed and checks only the win threshold. It ignores the interval and matching requirements. It cannot predict whether a new study will replicate. The [independent calculation](../tools/replication_law.py) checks both sets of quantiles and both win counts. The registered decision still uses the original draws.

</details>

| Panel · course | Ever passed | Lost | Recovered | Lost again | Never passed | Failed at end |
|---|---:|---:|---:|---:|---:|---:|
| SH · live | 255,092 | 1,823 | 1,814 | 127 | 508 | 537 |
| SH · peer | 254,971 | 1,816 | 1,747 | 127 | 629 | 713 |
| NH · live | 255,029 | 1,924 | 1,910 | 115 | 571 | 596 |
| NH · peer | 254,802 | 1,932 | 1,842 | 113 | 798 | 907 |

A position counts at most once per column. It can lose a success, recover, and lose it again. The counts of slots that ever lost success differed by just eight. Peer had 227 more slots that never succeeded. Another 109 peer slots had succeeded before but missed at the final frame, compared with 25 live slots. Together these differences account for the final gap of 311 slots.

<details>
<summary>When did a student first stay above the 80% mark for three checks?</summary>

For each student and course, find the first three consecutive checkpoints at or above 80% on the weighted six-order measure. The first column is the beginning of the run. The second is when the third observation confirms it. A dash in both columns means that no run qualified by step 40,000. Steps with no new students on either side are omitted. Each student counts once per course.

| First step | Confirming step | Live | Peer |
|---|---:|---:|---:|
| 2,000 | 6,000 | 614 | 510 |
| 4,000 | 8,000 | 106 | 210 |
| — | — | 0 | 0 |

Compare the final B5 rate with each student's worst final bucket. For `decline`, take each bucket's highest observed rate minus its final rate. Average over buckets and then over students. A larger decline means a larger loss. The last column counts live values higher than, equal to or lower than peer, in that order.

| Measure | Live | Peer | Gap in points | Higher / equal / lower |
|---|---:|---:|---:|---:|
| B5 | 98.773810% | 97.595238% | +1.178571 | 318 / 300 / 102 |
| worst | 98.287736% | 97.303609% | +0.984127 | 317 / 290 / 113 |
| decline | 0.014286% | 0.020096% | -0.005810 | 16 / 683 / 21 |

At 6,000 steps, 614 live and 510 peer students had reached 80% in three consecutive frames. At 8,000 steps all 720 had done so in both arms. This relatively low threshold quickly stopped distinguishing the courses. It cannot replace the six-order check at each launch. [Student table](../report/replication_students.csv)

</details>

## Does the early ranking last?

Each cell shows the live-minus-peer gap in points for one priority and its rank. Positive values favor live. Ranking uses the exact gaps from largest to smallest, with equal ranks for exact ties.

| Priority | SH 6,000 | NH 6,000 | SH 40,000 | NH 40,000 |
|---|---:|---:|---:|---:|
| 012 | -0.009355 · 6 | +0.070916 · 5 | +0.150794 · 1 | +0.198413 · 5 |
| 021 | -0.003696 · 5 | +0.068307 · 6 | +0.150794 · 1 | +0.198413 · 5 |
| 102 | +0.007916 · 2 | +0.122649 · 2 | +0.139668 · 4 | +0.236463 · 3 |
| 120 | +0.002253 · 4 | +0.132274 · 1 | +0.139922 · 3 | +0.235145 · 4 |
| 201 | +0.006683 · 3 | +0.117294 · 3 | +0.138619 · 6 | +0.243052 · 1 |
| 210 | +0.012239 · 1 | +0.112278 · 4 | +0.139413 · 5 | +0.243052 · 1 |

All six NH differences were positive at 6,000 steps, with 120 first. At 40,000 steps, 120 ranked fourth and 201 and 210 shared first place. In SH, the two orders with negative early differences, 012 and 021, tied for first at the final frame. The early ranking changed with both the sample and the training stage.

<details>
<summary>Unseen rows, ties and whole-flight priorities</summary>

The first number is the original 012 gap. The next three add to it to give the final column. Changing only unseen rows keeps 012 at learned rows. Changing only ties keeps 012 at unseen rows. The residual measures the departure from additivity when both changes apply. Different actions can lead to different states later.

| Panel · steps | 012 | Unseen increment | Tie increment | Residual | All six |
|---|---:|---:|---:|---:|---:|
| SH · 6,000 | -0.009355 | -0.002171 | +0.053078 | -0.008255 | +0.033297 |
| SH · 40,000 | +0.150794 | -0.009509 | -0.001078 | -0.000794 | +0.139413 |
| NH · 6,000 | +0.070916 | -0.005516 | +0.087287 | -0.007303 | +0.145383 |
| NH · 40,000 | +0.198413 | +0.014510 | +0.029859 | +0.000270 | +0.243052 |

Now allow a new choice among maximizing actions at each step, or any affordable action on an unseen row. Each row covers 255,600 student and launch positions. The last two columns count positions where all six land but another path fails, and where all six fail but another path lands. The [SH branch audit](replication-branches-sh.json) uses the original policies and adds no students to the replication.

| Panel · course · steps | All six | 210 lands but some order fails | Additional failure | Additional success |
|---|---:|---:|---:|---:|
| SH · live · 6,000 | 250,890 | 123 | 1 | 0 |
| SH · peer · 6,000 | 250,813 | 179 | 0 | 0 |
| SH · live · 40,000 | 255,063 | 0 | 0 | 0 |
| SH · peer · 40,000 | 254,887 | 0 | 0 | 0 |
| NH · live · 6,000 | 250,643 | 116 | 1 | 1 |
| NH · peer · 6,000 | 250,409 | 199 | 1 | 5 |
| NH · live · 40,000 | 255,004 | 0 | 0 | 0 |
| NH · peer · 40,000 | 254,693 | 0 | 0 | 0 |

In both samples at the last checkpoint, every slot that passed 210 also passed all six orders. At 6,000 steps in NH, 116 live and 199 peer slots passed 210 but failed another order. Allowing a new choice at every tie also revealed one slot in each arm that passed all six yet had a path to failure.

**Two opposite examples in the new sample.** These exploratory paths come from the [branch search](../report/replication.json) at step 6,000. Each digit represents one tick. Mask 0 means no learned row, so every affordable thrust is available. Otherwise thrusts 0, 1 and 2 contribute 1, 2 and 4 respectively to the mask. Add the values for all top choices. At every tick discard each fixed priority that would have picked another thrust. The first tick that leaves no priorities is the conflict.

| Split · arm | Student | Launch | Fixed successes | Masks | Thrusts | Conflict tick | Outcome |
|---|---:|---|---:|---|---|---:|---|
| NH20 · peer | 5697793825 | (1, 0, 3) | 6/6 | `07111` | `12000` | 2 | crash |
| NH14 · peer | 5325898907 | (15, -4, 8) | 0/6 | `75444` | `02222` | 2 | soft |

- **NH20.** The first row is missing. Starting with 1 allows only 102 or 120. All three actions tie on the next row, so both priorities would pick 1 again. Switching to 2 exhausts the fuel and ends in a crash.
- **NH14.** The coordinate (15, −4, 8) was on the prior list. This path is a new finding. Starting with 0 in a three-way tie puts 0 ahead of 2. At the next tick mask 5 allows only 0 and 2. Reverse the preference here, pick 2 and use it three more times to land at velocity −1. All six fixed orders still count as failures.

Run `python -S -B tools/replication_readings.py --show` to check the launches, integer transitions, conflict ticks and outcomes given the published masks. Checking the masks themselves and the other branches requires the [full policy replay](replication-records.md).

The search found a counterexample in the old panel. At step 6,000 the live student with seed `6093455561` in SH32 landed under all six fixed priorities from `(1, 0, 3)`. The first choice has three tied actions. Taking 1 leads to `(1, 0, 2)` with exactly the same tie. A fixed order that picked 1 must pick 1 again. If it can switch to 2 instead, the craft reaches `(2, 1, 0)` without fuel. Three coasts lead to `(2, 0, 0)`, `(1, −1, 0)` and a crash at `(0, −2, 0)`. The six-order definition allows this student to pass at this checkpoint.

Run `python -S -B tools/replication_historical.py --witness` to enumerate these five paths directly from the archived policy. Each digit in the second column is one thrust.

| Fixed priorities | Thrust sequence | Outcome |
|---|---|---|
| 012, 021 | `0` | Soft landing |
| 102, 120 | `110` | Soft landing |
| 201, 210 | `2001` | Soft landing |
| None | `10` | Soft landing |
| None | `12000` | Crash |

</details>

## How much depends on a few starts or students?

Each row partitions the same observations. Cancel gains and losses within each unit before adding the positive and negative contributions in points. They sum to the original gap in each row. The last columns count the fewest units needed to reach half of that side's mass, taking the largest first.

| Unit | Positive / zero / negative | Positive | Negative | Half of gains | Half of losses |
|---|---:|---:|---:|---:|---:|
| split | 33 / 1 / 2 | +0.247020 | -0.003968 | 10 | 1 |
| dyad | 215 / 87 / 58 | +0.299925 | -0.056873 | 68 | 20 |
| student | 329 / 283 / 108 | +0.336942 | -0.093890 | 109 | 46 |
| bucket | 2 / 3 / 0 | +0.243052 | 0.000000 | 1 | 0 |
| coordinate | 37 / 1740 / 3 | +0.250988 | -0.007937 | 3 | 1 |

It takes 109 students to account for half of the positive contributions. By coordinate it takes just three, (14, −3, 7), (16, −2, 7) and (15, −4, 8). The first two emerged from the new data. The third was on the prior list. Of 1,780 coordinates, 1,740 made zero net contribution. A zero can also arise when wins and losses cancel.

<details>
<summary>Which units contribute the most on each side?</summary>

Rank contributions by absolute size after cancellation within each unit. A plus sign favors live and a minus sign favors peer. The sum covers the listed units only. For equal values, keep the first in enrollment order, bucket number or coordinate order. At most five are shown per side, even at a tie. Student IDs are random seeds. For each pair, the number after the slash is its position in that split. The amounts in parentheses are contributions in points before any omission or reweighting.

| Unit and sign | Sum in points | IDs and individual contributions |
|---|---:|---|
| split + | +0.070096 | NH11 (+0.015079) · NH12 (+0.014810) · NH27 (+0.013492) · NH32 (+0.013492) · NH07 (+0.013223) |
| split − | -0.003968 | NH34 (-0.003175) · NH28 (-0.000794) |
| dyad + | +0.018509 | NH32/8 (+0.004762) · NH11/7 (+0.003968) · NH02/5 (+0.003429) · NH05/7 (+0.003175) · NH07/2 (+0.003175) |
| dyad − | -0.011905 | NH08/7 (-0.003175) · NH21/7 (-0.003175) · NH22/8 (-0.002381) · NH01/1 (-0.001587) · NH03/4 (-0.001587) |
| student + | +0.013223 | 6018724921 (+0.003175) · 6109410323 (+0.002905) · 5302221220 (+0.002381) · 5420319325 (+0.002381) · 5966888227 (+0.002381) |
| student − | -0.008730 | 5860743411 (-0.002381) · 5468823266 (-0.001587) · 5310007457 (-0.001587) · 6139554575 (-0.001587) · 6259992100 (-0.001587) |
| bucket + | +0.243052 | B5 (+0.235714) · B4 (+0.007338) |
| bucket − | 0.000000 | — |
| coordinate + | +0.151587 | (14, -3, 7) (+0.052381) · (16, -2, 7) (+0.039683) · (15, -4, 8) (+0.038095) · (15, -2, 7) (+0.013492) · (4, 1, 3) (+0.007937) |
| coordinate − | -0.007937 | (12, 1, 5) (-0.003968) · (10, -2, 6) (-0.003175) · (4, 1, 2) (-0.000794) |

The [student](../report/replication_students.csv) and [coordinate](../report/replication_coordinates.csv) tables also support an [independent check](../tools/replication_concentration.py) of all five groupings at 6,000 and 40,000 steps and for both areas.

</details>

### Three starts named in advance

Omit every occurrence of a specific start, restoring each affected bucket's original weight. The two middle counts refer to the original start. The final columns summarize the remaining panel. [Inspect the earlier counterexample](../report/replication.html#lang=en&case=prior_1&to=replay) under the new assignment.

| Start | Splits with start | Live alone | Peer alone | Gap after omission in points | Wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| (4, 1, 3) | 7 | 33 | 23 | +0.235722 | 33 / 0 / 3 |
| (15, -4, 8) | 7 | 59 | 11 | +0.205914 | 33 / 1 / 2 |
| (15, 1, 6) | 7 | 0 | 0 | +0.244289 | 33 / 1 / 2 |

In 032, dropping (15, 1, 6) left 25 wins, 4 ties and 7 losses with a gap of +0.136075 points. In NH, (15, 1, 6) appeared in seven splits. None of its 140 slots passed all six under only one course. Dropping it leaves 33 wins. Among the three prior cases, dropping (15, −4, 8) changes the NH difference most.

### Searching the panel for adverse omissions

Omit a single coordinate everywhere it appears, or one reciprocal student pair. Recompute the interval on the original 64,000 sets of split indices. The joint column checks the lower endpoint and sign count. Practice matching was assessed on the registered sample only.

| Panel · omitted unit | Trials | Positive lower limit | At least 27 wins | Both |
|---|---:|---:|---:|---:|
| SH · coordinates | 1,782 | 1,782 | 1,773 | 1,773 |
| SH · dyads | 360 | 360 | 354 | 354 |
| NH · coordinates | 1,780 | 1,780 | 1,780 | 1,780 |
| NH · dyads | 360 | 360 | 360 | 360 |

In SH, dropping any one of nine coordinates or six pairs brought the win count below 27. In NH, every single omission retained a positive lower bound and at least 27 wins. Dropping (14, −3, 7) left the smallest gap, +0.191745 percentage points, with 33 wins. Dropping (16, −2, 7) left the fewest wins, with 30 wins, two ties and four losses. Both coordinates were identified after reading the NH results. The [NH](replication-deletions-nh.json) and [SH](replication-deletions-sh.json) records include specific examples.

<details>
<summary>What if we remove a whole family of starts?</summary>

Each of the first three rows omits all coordinates sharing a height, initial velocity, or both, including every fuel level at those coordinates. The `two` row covers every pair of distinct coordinates. The `prior` row drops the three named coordinates together. These are simultaneous omissions across all appearances. Each affected bucket keeps one fifth of its split's weight. An empty bucket makes the comparison unavailable. The lowest gap and the fewest wins can occur on different omissions. The win column alone does not test the full decision rule.

| Omission | Sets | Unavailable | Smallest gap in points | Fewest wins | Sets below 27 wins |
|---|---:|---:|---:|---:|---:|
| height | 16 | 0 | +0.187703 | 29 | 0 |
| speed | 6 | 0 | +0.209198 | 29 | 0 |
| height_speed | 89 | 0 | +0.192965 | 30 | 0 |
| two | 1,583,310 | 0 | +0.152370 | 29 | 0 |
| prior | 1 | 0 | +0.199577 | 33 | 0 |

Across 1,583,310 ways to omit two coordinates, at least 29 wins remain. Omitting all three prior coordinates together leaves a difference of +0.199577 percentage points and 33 wins. We did not estimate a new interval for each combination.

</details>

After both endpoints were known, a [post hoc stress test](replication-stress.md) allowed targeted removal of the most influential student pairs, keeping at least one pair in each split. The first two numbers are minimum pair counts to break the win criterion and erase the positive mean respectively. Capping removals one pair short of the first threshold gives a conservative floor for the bootstrap lower limit over all such omissions. The last column removes the most favorable pair in every split.

| Panel | Below 27 wins | Mean ≤ 0 | Cap | Floor in points | One per split, W / T / L |
|---|---:|---:|---:|---:|---:|
| SH | 1 | 43 | 0 | +0.082540 | 23 / 3 / 10 |
| NH | 9 | 86 | 8 | +0.115574 | 28 / 3 / 5 |

**The selection of pairs matters.** Removing just one pair can reduce SH below 27 wins. NH takes at least nine. One such omission leaves 26 wins, a mean gain of +0.224715 points and an interval lower endpoint of +0.159925. Removing the largest contributing pair from every split, 36 pairs in total, still leaves 28 wins. Both selections use the observed grades. They cannot tell us whom to enroll.

[Coordinates](../report/replication_coordinates.csv) · [Splits and pairs](../report/replication_omissions.csv) · [Post hoc stress test](replication-stress.md)

## A separate fixed course

Only after sealing and independently checking the main result did we apply the 1142 fixed course to the same 720 students. That cost another 28,800,000 steps. This comparison is exploratory. It uses only the draw and step checks of the bucket distributions and the original resampling method. Differences are in percentage points.

| Comparison | Live | Fixed | Gap | Nominal 95% interval | Split wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| NH · clock | 99.604343% | 99.135894% | +0.468449 | [+0.354133, +0.586972] | 32 / 1 / 3 |

The five fixed-course counts and the live counts suffice to reproduce the gap. Run `python -S -B tools/replication_readings.py --fixed` without rebuilding the report. The interval and split votes need the split-level results obtained by replay.

| Bucket | Live passes | Fixed passes | Positions per arm | Gap within bucket | Contribution to gap |
|---|---:|---:|---:|---:|---:|
| B1 | 77,040 | 77,040 | 77,040 | 0.000000 | 0.000000 |
| B2 | 64,080 | 64,080 | 64,080 | 0.000000 | 0.000000 |
| B3 | 51,120 | 51,120 | 51,120 | 0.000000 | 0.000000 |
| B4 | 37,873 | 37,859 | 38,160 | +0.036688 | +0.007338 |
| B5 | 24,891 | 24,310 | 25,200 | +2.305556 | +0.461111 |

| Measure | Limit | Pooled | Largest split value | First split at maximum | Splits over limit |
|---|---:|---:|---:|---|---:|
| draw_tv | ≤ 0.030 | 0.00131361 | 0.01062492 | NH10 | 0 |
| draw_gap | ≤ 0.015 | 0.00107887 | 0.00223594 | NH15 | 0 |
| step_tv | ≤ 0.030 | 0.01660375 | 0.03225625 | NH20 | 2 |
| step_gap | ≤ 0.015 | 0.01478205 | 0.02896375 | NH13 | 23 |

Limits apply before rounding. A split can exceed several limits. The comparison retains all 36 splits. [See the fixed course and its four checks by split](../report/replication.html#lang=en&to=fixed).

**The fixed course passed the pooled exposure check, but only 13 of 36 splits passed individually.** Keeping all splits, live trailed in NH08, NH34 and NH36, tied in NH25 and led in the other 32. At least one exposure limit was exceeded in 23 splits. Differences in practice distributions could account for part of the gap. This comparison describes these particular courses and cannot attribute the entire difference to feedback.

## Independent checks

From the checkout root, `python -S -B tools/replication_endpoint.py --report` reconstructs the primary result from the records. `python -S -B tools/replication_readings.py` checks numerical tables in both languages. See the [reproduction commands](replication-records.md), [planned descriptive checks](replication-diagnostics.md) and [machine-readable results](../report/replication.json). All follow-ups leave the primary decision unchanged.
