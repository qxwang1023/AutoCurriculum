# What is independently checkable in 033?

[中文](replication-validation.zh-CN.md) · [Results](replication-results.md) · [File format and commands](replication-records.md) · [Table definitions](replication-tables.md)

The main contrast can be recovered from 7,200 one-byte counts plus their identities, denominators and integrity checks. A stronger check reconstructs training and asks whether each count follows from the recorded policies and starts. Both checks use the public inputs. Only the second needs to repeat practice.

## Order of decisions

| Public commitment | What was fixed |
|---|---|
| `f72ccf6` | [One comparison](../configs/replication.json), [roster](../configs/replication-roster.json), recovery rule and thresholds |
| `4d3a20e` | Corrected the written height after a hand-calculated ground crossing. The terminal velocity, result, masks and calculation were unchanged |
| `a162bb2` | [Descriptive diagnostics](../configs/replication-diagnostics.json) before enrollment practice |
| `3d989c5` | [Bound program](../runs/1150/manifest.bin), prior sources, study inputs and roster |
| `6c4eaf4` | All primary practice records and [training seal](../runs/1150/training.bin) |
| `e9ca7ec` | [Exploratory interval checks for omissions](../configs/replication-rechecks.json) after practice and before grading |
| `e52da30` | [Complete training reconstruction](../runs/1150/verified.bin) before offline grading |
| `a5b1b9d` | [Exploratory failure partitions](../configs/replication-decisions.json) during grading, before reading any new score |
| `b5994b5` | All 36 sets of outcomes and the [complete index](../runs/1150/index.bin) before the first panel estimate |
| `2d97ff9` | [Post hoc sensitivity to groups of pairs](../configs/replication-stress.json), after both endpoints were known |

In a full clone at the 033 release, `python -S -B tools/replication_lineage.py` checks the first-parent order and compares file contents with Git objects. It also checks that the first independent path audit preceded fixed-course training. A commit history can demonstrate the order of published evidence. It cannot authenticate a private clock, determine when someone read a score, or rule out an unrecorded trial.

The [enrollment audit](replication-enrollment.md) identifies the reproducible and local portions of the collision checks. Both new split and student seeds came from the one fixed draw. The seeds describe synthetic learners. They contain no participant data.

## From a seal to a landing

- **Arithmetic.** `python -S -B tools/replication_endpoint.py --report` reads the original SH miss sets and the NH byte records. It uses rational student proportions and independent multiplicities of split draws. It checks both endpoints, signs, interval ranks and the NH report. The draw and numerator hashes are exposed so equal rounded results need not be accepted as equality of the underlying samples.
- **Training.** Each primary split was regenerated from its practice list and the verified student and teacher programs. Its digest includes assignments, every teaching decision, terminal flags, charged actions, snapshots and the policy stream. The teacher sees only completed practice episodes. Only detached greedy policies go to the offline simulator. The 36 training locks matched before any NH held-out grading.
- **Direct simulation.** The [separate interpreter](../tools/replication_verify.py) decodes every frame, compares all mask entries and checks the reachable state, remaining time, legal thrust, outcome and branch membership at every step. In addition to the six whole-flight priorities it covers changes restricted to empty or tied rows. The original 012 is common, hence 16 distinct evaluation rules. The [primary census](replication-paths-primary.json) covers 171,763,200 flights and 816,151,870 actions. The [exploratory census](replication-paths-clock.json) covers 85,881,600 flights and 409,654,219 actions.
- **Separate implementation.** The two Python trainers share classroom code. The JavaScript check repeats the draws, generator, live feedback, schedule exchange, learner updates and ordered flights using a separate implementation. Python checks the transmitted records and verifies commitments. All 360 pairs in the primary comparison reproduced the practice commitments and ordered outcomes. We also checked 4,106,460 branch nodes, two examples with changing priorities, six complete replay cases and the 703 slots where just one course passed all six. Frame, student and practice-visit statistics agreed. The fixed-course replay reproduced the outcomes and statistics across 21 frames for all 720 students. In both comparisons the 3,816 live integer numerators, serialized in the same order, gave SHA-256 `868a0c6f9125f4a1719cd3195148ab9fda77dc9ef7397ae6ede525ea83254936`. The fixed-course run omitted the two-arm examples and practice-visit comparisons.
- **Older viewer.** `python -S -B tools/retention_node.py --minutes 150 page --mode all` checked the 032 browser code against all 36 SH splits and 16 SC splits. SH31, SH32, SH33, SH34 and SH36 each contributed 7,156,800 flights to this pass. Together the two panels covered 49,392 frames, 16,110,864 positions and 257,773,824 ordered flights. This was a numerical check of the viewer code in Node. The SC flights do not enter the confirmation. In a second pass, offline Chrome 159 opened the unmodified 032 HTML file for each of the five outstanding SH splits. All 35,784,000 flights used the policies and starts in that file. Each split reproduced its original ordered outcome digest. No network requests or page errors were observed. Run `python -S -B tools/replication_node.py legacy --split SH31` for one split.

The fixed physical domain makes exhaustive checks possible. The [finite checks](../tools/replication_finite.py) cover all 65,536 outcome words and all 2,097,152 binary histories of length 21. [Historical calibration](../tools/replication_calibrate.py) also checked the original SH scores, event counts and 3,564 omissions using archived policies. An additional replay using policies archived in 1142 checked 257,644,800 flights and 1,224,728,216 actions over all three SH courses and 21 checkpoints. Each split matched the 1149 ordered outcomes and the 032 J and S curves. For live and peer at steps 6,000 and 40,000, Python and JavaScript agreed on 4,143,133 reachable nodes and the [counterexample](replication-branches-sh.json). For all 556 positions where only one course succeeded under every priority, both implementations checked the [first irreversible actions](replication-decisions-sh.json) on failing flights. These computations all use the same historical sample.

## Recovery and failed checks

The excluded PT01 pilot exposed an incorrect use of a multi-order word as a binary success. A guard stopped the timing script. Projecting the six relevant bits and testing equality to 63 corrected that pilot. The change preceded NH practice. Both pilot runs count toward the engineering cost.

For the interrupted pilot the separate execution produced the same 3,692,499 canonical bytes as the continuous one. Eight deliberate changes to proposals, actions, outcomes, snapshots, shared random inputs, step charging and the two donation directions were rejected. The [restart tests](../tests/test_replication_recovery.py) use an isolated directory to exercise actual process exits, interruption around atomic renames and a preserved stop marker. Their synthetic fixtures test file handling.

In the real NH run a controlled exit followed the first atomic training write. An uninterrupted reconstruction regenerated all 113 bytes of [T01.bin](../runs/1150/T01.bin), with SHA-256 `22fdf6b5db8188272e1171dc404eab201ba80b53a0f82904508228ac7ba91118`. The resumed run added the other 35 splits. The original file stayed in place. A clone can check the bytes and replay the split. The process exit, elapsed time and original modification time are local observations.

During direct verification, after all primary grades were sealed, the second interpreter reached a batch time limit in NH28 and exited with code 75. No complete audit receipt existed at that point. I checked the ordered outcome digests of all 27 completed splits against their sealed observations. This covered 128,822,400 flights and 611,072,464 actions. The log was preserved. No partial work on NH28 was used. Reconstruction resumed at the first pair in that split. The last nine splits covered 42,940,800 flights and 205,079,406 actions. The longest batch in that continuation took 61.163 seconds. Each ordered outcome digest matched its sealed observation. The original checker combined the complete split records in enrollment order, with no gaps or duplicate splits. The [path receipt](replication-paths-primary.json) can be checked from scratch with `python -S -B tools/replication_verify.py --all --minutes 240 --receipt check`, without either local log.

After both path audits were sealed, the first attempt to build the analysis tables hit the 145-second batch guard in NH12 while checking the states visited during practice. The local script exited with code 1 after about 1,376 seconds. The first 11 complete splits accounted for 17,600,000 replay steps. The unfinished split could have used up to 1,600,000 more. Its exact count is unknown. No report or derived tables were written. After saving the log and rechecking the sealed inputs, we restarted at NH01 and recorded CPU time and maximum batch duration by split. The time guard and all scoring rules stayed in place.

The second attempt also stopped in NH12, with exit code 75. The first 11 splits and nine pairs in the next split accounted for 19,040,000 steps. The guard reported a timeout at 148.471 seconds for pair ten, with up to 160,000 additional replay steps in progress. We discarded both partial analyses. To limit the impact of an interruption, [read-only reconstruction](../autocurriculum/replication/visited.py) now separates practice from the visit check for a pair and incorporates it only when both batches pass. Only a batch timeout permits up to two fresh reads of the same input. Each read keeps the original time, stop, memory and space limits. A discrepancy ends the check. The sealed training program, scoring program and evidence stayed unchanged.

After [synthetic tests](../tests/test_replication_visit_recovery.py) of the merge, stop and failure paths, we simulated two timeouts on the first pair in SH11, one after practice and one after the visit check. Practice, visits and examples matched after the retry. The 35,785-byte canonical summary retained SHA-256 `549c496edd4288a1e72015ff4ada24b6ef25e40618ee1891146eaeebc3122017`. This test added 1,760,000 historical replay steps, including 160,000 for repeating the first pair.

A pause request ended the third build after the seventh pair in NH16. The first 15 splits and those seven pairs accounted for 25,120,000 replay steps. The intermediate tables existed only in memory. On resumption we checked all 85 records and both indexes, then began a fresh build at NH01. The three interrupted builds accounted for 61,760,000 completed replay steps, all separate from the original practice budget.

## Resource accounting

[Machine-readable effort](replication-effort.json) covers original practice and the replays through both independent path checks. One student in one course always costs 40,000 training steps. The 28,800,000 live and 28,800,000 peer steps make up the primary experiment. The 720 live students already produced the 720 donor schedules. There were zero additional donors, paid probes or separate environment steps for schedule generation. The exploratory fixed course reused the 720 identities.

| Stage | Original steps | Complete replays | Elapsed s | Longest batch s | Reported peak bytes |
|---|---:|---:|---:|---:|---:|
| training | 57,600,000 | 0 | 2,367.750 | 8.973 | 57,044,992 |
| uninterrupted-NH01 | 0 | 1,600,000 | 69.055 | 7.482 | 53,620,736 |
| verified | 0 | 57,600,000 | 2,824.207 | 10.153 | 73,969,664 |
| index | 0 | 57,600,000 | 2,731.359 | 8.751 | 78,032,896 |
| primary-paths | 0 | 57,600,000 | 8,660.757 | — | 68,079,616 |
| clock | 28,800,000 | 0 | 1,216.537 | 58.916 | 52,076,544 |
| clock-verified | 0 | 86,400,000 | 5,020.255 | 79.368 | 71,180,288 |
| clock-index | 0 | 28,800,000 | 922.220 | 2.882 | 72,863,744 |
| clock-paths | 0 | 28,800,000 | 2,085.255 | 6.076 | 74,256,384 |

The dash in `primary-paths` means the interrupted process exited without a final maximum duration. Elapsed time for this stage includes the first log's lifetime from creation to last write and the continuation process time. Memory is the highest reported working set. The interruption prevents a claim that every batch finished within 150 seconds. The abandoned part of NH28 consumed between zero and 1,600,000 additional practice replay steps. No exact count was saved. These partial steps and any incomplete flights are outside the complete replay subtotal.

Original practice totaled 86,400,000 steps including the 28,800,000 exploratory steps. The 318,400,000 regenerated steps include the NH01 recovery comparison. Verifying the fixed course also reconstructed the two primary arms to check matching. Flight actions on frozen policies are separate from practice.

The 720 live runs supplied the complete courses for the other students in each pair. No extra donors were trained. Selecting exercises or reading the donated schedule is part of practice time. The independent transcript checks are additional work.

| Course | Practice, s | Of which selection or tape access, s | Transcript checks, s |
|---|---:|---:|---:|
| live | 580.060 | 422.026 | 1,055.521 |
| peer | 141.009 | 7.885 | 430.511 |
| clock | 296.324 | 37.474 | 783.572 |

The phase totals also cover setup, checks and saving records. Elapsed values include contention on one Windows machine running CPython 3.14.6 with one numerical thread. They do not predict execution time on another system.

This subtotal excludes 2,080,000 engineering steps on PT01 and 89,600,000 historical steps for calibration and observer comparisons. Further analyses, report builds, language checks, validation and restoration have their own costs. Through completion of both language checks we recorded a further 234,560,000 NH replay steps. Three interrupted builds accounted for 61,760,000, one complete build for 86,400,000 and the independent teacher and learner checks for another 86,400,000. This brings complete NH replay steps to 552,960,000 at that point. Two SH11 recovery checks added 3,360,000 historical steps for a total of 92,960,000. The full build, primary language check and fixed-course language check took 10,781.908, 10,449.247 and 3,211.887 seconds, with longest batches of 82.527, 84.142 and 22.963 seconds respectively. These counts exclude later command-line examples and replays from extracted source. None increase the number of independent student pairs.

At entry the four-digit record pool had 17,541 bytes available. The primary series used 13,928 bytes. The exploratory arm added 1,606 for a total of 15,534 across 85 files. Allowing another 265-byte temporary write gives 15,799, within the 16,000-byte study allocation. At rest the two cumulative margins were 2,007 and 7,996,634 bytes. Reconstructing every training detail requires the exact bound program and compatible arithmetic. A digest alone cannot restore a trajectory.

## Checking a copy

**With full Git history.** At the 033 release commit, run `python -S -B tools/replication_lineage.py` to check the order of registration, training, sealing, verification and scoring. A GitHub source snapshot lacks commit history but still contains the data for recomputing the primary table and running the commands below. The numbered `source.zip` alone omits the records and published reports.

**Local records.** The original timings, process peaks, pause signal and interruption points can only be checked against the original machine logs. The [expense record](replication-effort.json) preserves measurements for the listed stages. Another machine can repeat the scientific computations but cannot recover those timings from seeds. The implementations share the task definition, roster and commitments. Their agreement cannot establish that the simulation represents a real classroom.

The commands below check a release in place. Run one at a time. The last two use a fresh extraction of the numbered source archive and the corresponding data and report in the same checkout. The source ZIP does not duplicate the run directories.

```sh
python -S -B run.py replication view
python -S -B tools/replication_readings.py
python -S -B tools/replication_stress.py --receipt check
python -S -B tools/package.py 033 --check-report --restore
python -I -S -B tools/replication_restore.py view
python -I -S -B tools/replication_restore.py replay --split NH01
```

See [the full replay commands](replication-records.md) for all policies, both controls, timing and branch checks. The quick view confirms the scored evidence and file contents. It does not repeat millions of practice decisions.
