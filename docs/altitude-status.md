# 034 checkpoint · How early can a higher start become unrecoverable?

[中文](altitude-status.zh-CN.md) · [Registration](altitude-protocol.md) · [Launch audit](altitude-origins.md) · [Previous comparison](replication-results.md)

**The high-start advantage remains an open question.** All 36 NH practice histories and the pooled match were reproduced. Original evaluations matched on 6 of 36 splits. The remaining 30 must pass before high-start scoring can begin.

Of 394 feasible high starts, 38 allow a first move that makes a soft landing impossible. Every legal first move leaves a route on the other 356. Those are physical limits. We still need the actual flights to locate the first irreversible decisions.

## Established results

The original comparisons below were recalculated from sealed records at heights 1–16. The same student must land on the same exercise under all six action priorities. The intervals resample paired whole splits. The panels stay separate.

| Tasks and students | Live | Peer | Gap (pp) | 95% interval (pp) | Wins / ties / losses |
|---|---:|---:|---:|---:|---:|
| 032 SH original | 99.621518% | 99.482105% | +0.139413 | [+0.082540, +0.200779] | 27 / 2 / 7 |
| 033 NH original | 99.604343% | 99.361291% | +0.243052 | [+0.185100, +0.300494] | 33 / 1 / 2 |
| 034 NH high, primary | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured |
| 034 SH high, separate check | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured |

The fifth original NH bucket had just zero or one spare fuel unit. It contributed **+0.235714 points** to the gap. Omitting it leaves **+0.009172 points** across the other four equally weighted buckets, with 10 wins, 25 ties and one loss. All 1,780 distinct NH holdouts appeared somewhere in SH. Earlier studies also used the 415 feasible launches at heights 17–20. They serve as a bridge.

The [fixed grid](../configs/altitude-grid.json) crosses integer heights 21–24 with initial velocities −4 to 1 and fuel 0–24. The original dynamics, 24-tick deadline and ceiling of 40 remain in force. The minimum-fuel recursion and an independent reverse search agree on every start. Of 600, 206 are infeasible. The feasible counts by bucket are **58, 120, 96, 72 and 48**. Each bucket receives a fifth of the weight.

The [historical inventory](../configs/altitude-history.json) found none of the 394 starts on the reviewed initial exercise lists. Eighteen coordinates appeared as cutoffs in other fuel representations. They stay in B5 with a separate omission check planned. Even allowing every legal action from all 1,782 original tasks, [116 exact states](altitude-support.md) could never be practice decision points. Other fuel values can still reach the same table rows. Actual exposure requires the student's own practice history.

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

## Which evidence can be resumed?

| Stage | Complete splits covered by files | What remains |
|---|---:|---|
| [Practice](../runs/1151/practice.bin) | 36/36 | All 720 students in both arms matched the original records |
| Original held-out evaluation | 6/36 | 5 blocks starting at `V02.bin`, each with six splits, 355 tasks per split, 21 frames and 16 rules |
| Higher starts | 0/36 | Nine H blocks, index, committed closure, interval and decision |
| Diagnostics | No high-start flights | First losses, attribution, separate SH check, [six tables](altitude-tables.md), scored page and 034 archive |

The first practice attempt reached its 180-minute limit after 28 complete splits and eight more pairs. It logged 46,080,000 completed steps and produced no receipt. The second attempt restarted from NH01 with a 240-minute allowance and finished in **12,666.9 seconds** on one shared CPU thread. It replayed 57,600,000 steps over 471 guarded batches. The longest batch took 64.943 seconds. Process peak working set was 71,217,152 bytes. Earlier partial work does not enter the sample.

[NH01–06](../runs/1151/V01.bin) matched all original evaluation commitments in 2,088.2 s. The block required 9,600,000 reconstructed steps and 28,627,200 logical flights. These are separate computational costs. All attempts together added **zero paid study steps**. The step totals omit any unfinished pair. Local timing and interrupted progress come from the execution logs. A checkout can verify the durable records and reproduce the computation, but cannot establish the original timing.

## Read back the checkpoint

All **1,046 regression tests** passed with no skips. Synthetic cases check every clean file boundary, interrupted writes, changed bytes, missing records and premature closure. They never enter either student panel.

Use a full checkout with CPython 3.14.6 and its standard library. Run these commands one at a time. They leave 1151 unchanged.

~~~sh
python -S -B run.py altitude preflight
python -S -B tools/altitude_binding.py plan
python -S -B tools/altitude_progress.py --json
python -S -B tools/altitude_prior.py
python -S -B -m unittest discover -s tests -p "test_altitude*.py"
~~~

Expect 104 bytes and the next study file `V02.bin`. The [independent reader](../tools/altitude_progress.py) exposes only coverage and binding status. It treats any H payload as opaque bytes. It cannot establish when a file was generated or replace the Git history checks. The [earlier offline comparison](../report/replication.html#lang=en) stays available. Test fixtures and the hand example supply no measured high-start rate.

To repeat the complete practice computation, use a separate full checkout of [the version before the practice receipt](https://github.com/qxwang1023/AutoCurriculum/commit/54cba151f97d1a316b5183fcf04bded67a1fed27) and run `python -S -B run.py altitude practice --minutes 240`. In the current checkout that command reuses the existing receipt. Never remove completed records. In a new research window, `python -S -B run.py altitude verify --resume --blocks 1 --minutes 90` attempts **one** new original block. Adjust the command allowance to local throughput. Follow the [commit order](altitude-records.md). Only after all six V blocks are committed and `tools/altitude_binding.py prior` passes may scoring start. Keep estimates sealed until the full index and separate closure have been committed and verified.

Each split, arm and bucket can contribute at most 2,400 hits. The 360 counts take 720 bytes. The 1,596-byte complete study needs at most 1,884 bytes including two write reserves. That leaves 123 bytes under the four-digit directory limit.
