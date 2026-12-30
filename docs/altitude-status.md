# 034 checkpoint · How early can a higher start become unrecoverable?

[中文](altitude-status.zh-CN.md) · [Registration](altitude-protocol.md) · [Launch audit](altitude-origins.md) · [Previous comparison](replication-results.md)

**Whether the live schedule retains its advantage at altitude is unmeasured.** Of 394 feasible high starts, 38 allow a first action that makes a soft landing impossible. For the other 356, every legal first action leaves a successful route. Exhaustive physics checks establish these limits. Finding where the two schedules actually fail requires replaying the frozen students.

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

## Verifiable checkpoint

The 36-byte [plan](../runs/1151/plan.bin) binds the [program](../configs/altitude-program.json) and [inputs](../configs/altitude-inputs.json). Work stopped before the production replay. No new study training or model selection took place. Original rates still describe the original holdouts.

| Stage | Available | Pending |
|---|---|---|
| Procedure | Source, configuration, worked cases, artificial policies and independent engine checks | Full 36-split NH practice check, `practice.bin` |
| Admission | Recalculated 033 grades and matching criteria from old records | Replay of original 355 tasks per split, `V01.bin` through `V06.bin` |
| Primary estimate | Denominators, decision rule and lossless storage bounds | `H01.bin` through `H09.bin`, index, committed pointer, interval and verdict |
| Diagnostics | [Source](../autocurriculum/altitude), [page templates](../web/altitude), [output specification](altitude-tables.md) | Observed loss sites, attribution, SH check, six tables, scored bilingual page and 034 archive |

Engineering checks used constructed policies and PT01 development exercises outside the study. Browser checks covered disconnected use, controls, languages, narrow screens, downloads and error messages with artificial data. These checks supply no estimate at altitude. The [033 replay](../report/replication.html#lang=en) remains available.

All 1,042 tests passed with no skips. Both `demo` and `smoke` passed. Per-split trajectory digests agreed in two runs of 36 artificial splits. The first export rejected negative decimals. The corrected exporter generated all six tables. An independent reader checked 396 actions on 72 artificial flights and located 32 first losses. All 35,677 earlier records, 166 report files and 99 archive files matched the initial inventory.

Run these commands individually from a full checkout with CPython 3.14.6 and its standard library. They leave 1151 unchanged.

~~~sh
python -S -B run.py altitude preflight
python -S -B tools/altitude_binding.py plan
python -S -B tools/altitude_prior.py
python -S -B tools/altitude_origins.py
python -S -B tools/altitude_duration.py --boundaries
python -S -B tools/altitude_support.py
python -S -B -m unittest discover -s tests -p "test_altitude*.py"
~~~

Preflight should report three `False` gates and `practice.bin` as the next record. To continue in a separate research session, the first writing command is `python -S -B run.py altitude practice --minutes 180`. It reconstructs all 36 splits. An interruption restarts that stage. Preserve `plan.bin`. Follow the [record sequence](altitude-records.md), committing the successful practice check alone, then running `verify` and committing the full set of V blocks. Require `python -S -B tools/altitude_binding.py prior` before `score`. Read results only after all high records and the index are complete and the closure pointer is committed and verified. Missing values cannot be treated as zero. The procedure, seeds, teacher 1127, fuel representation 089, 40,000 steps and 36 × 20 paired design stay fixed.

A single split, arm and bucket has at most 20 × 120 = 2,400 successes. All 360 unsigned 16-bit counts take 720 bytes. The complete planned evidence occupies 1,596 bytes or at most 1,884 with two write reserves. That leaves 123 bytes of headroom under the existing four-digit run limit. Verification requires the original records and full commit history available in the repository. A previous source archive alone lacks those inputs.
