# Does the advantage survive a higher start?

[中文](altitude-protocol.zh-CN.md) · [Main design](../configs/altitude.json) · [Descriptive analyses](../configs/altitude-diagnostics.json) · [Launch audit](altitude-origins.md) · [Input ledger](../configs/altitude-inputs.json) · [033 protocol](replication-protocol.md)

## One question

For the NH students after 40,000 charged practice steps, does live teacher 1127 retain its advantage over the reciprocal peer course on 089 when the starting height rises to 21–24? The endpoint is the live-minus-peer difference in the proportion of **student and launch pairs that succeed under all six fixed orders**. A mean gain alone does not meet the evidence rule. There is one population, one endpoint and one test of the positive claim.

The earlier NH numbers are known. On the original 355 held-out starts per split, live achieved 99.604343% and peer 99.361291%. The difference was +0.243052 percentage points with a nominal 95% interval of [+0.185100, +0.300494] and 33 wins, one tie and two losses. The tightest fuel bucket contributed +0.235714 points. Dropping it and averaging the four remaining buckets left +0.009172 points. All 1,780 distinct NH held-out coordinates had previously appeared in SH. The 415 feasible starts at heights 17–20 have also been studied. Use those as a transition band.

This design evaluates the same trained policies on different initial conditions. It supplies no new students or dynamics. A high coordinate may have been reached on a practice flight. A different fuel level may share its table row. No method, fuel representation, practice schedule, subject or threshold is reselected using these results.

## Who flies and what is charged

Use the [complete 1150 roster](../configs/replication-roster.json) in order from NH01 to NH36. The [ledger](../configs/altitude-inputs.json) identifies the split seeds and the full ordered list of student seeds. Freeze the original role digests, practice protocol and input identities. Pair adjacent students within each split in both directions. Each of the 20 students supplies a live course and receives a peer course. Use the original shared proposal streams, learner randomness, ordered task exchange, clipping and cyclic tail of 256 draws. Charge the unfinished episode through step 40,000. The teacher sees only completed practice episodes.

The original 57,600,000 charged steps already include the two directions of the donor exchange. **New charged practice, probes and donors are all zero.** Report the cost of deterministic reconstructions, independent checks, engineering trials and evaluation flights separately. Rebuilding a practice record does not increase the number of independent observations.

Timing uses only the previously excluded PT01 pair on practice and development starts. One production and one reference pass of 160,000 steps each took 4.905 and 5.411 seconds before registration. The production transcript with its audit rows used 3,692,499 bytes in memory. The two decoders agreed. The original 21-frame score calculation over 355 development starts and 16 rules took 0.619 seconds for four policies. The independent six-order diagnostic took 0.368 seconds for 8,520 flights. Actual throughput can differ on a shared CPU.

## Admission before any high evaluation

1. Commit this registration and the machine-readable designs, including the [source catalog](../configs/altitude-history.json) and the [exact grid](../configs/altitude-grid.json). Before formal reconstruction bind that revision, the quantitative source digests, the 033 release, the original decoder, roster, old primary receipts and the launch digests to a separate program identity. The old release is `0c628e204977846016fecd3bad792407b24f69ef`. The 1150 program is `c92b2af61709b79c60e01f905e138cfe8f9a30ea80fed3ca15b1b69f5866d2ae`.
2. Require the entire 1150 primary chain of 76 files. Restore every split with the reference student, using practice alone. Verify all training histories, numerical and policy commitments and the six unrounded match quantities against each T record. Recompute the pooled gate from the full practice windows and transfers. A discrepancy or failed gate blocks the new evaluation. The previously reported 36 split passes must also be reproduced.
3. Using the sealed production program on the same inputs, regenerate each split and compare its T commitment before exposing evaluation starts. Verify all 355 old held-out starts, 21 frames and 16 rules. Check the ordered outcome digest and all 200 endpoint counts against the corresponding Y record. This is 171,763,200 old logical flights per full two-arm pass. Complete and record all 36 checks before the first trained high-grid observation.
4. To score a high block, again restore one whole split in memory, repeat its T and Y checks, and detach verified read-only policies. Use only the final frame in the primary scorer. Repeat for every split. Seal the complete ordered index in Git **before viewing any high estimates**. A prefix may report progress and costs only. A changed lock or incomplete panel stops inference.

The original pooled gates apply separately to draws and paid steps. Average the within-student bucket shares in each 2,000-step window. Mean total variation across the 20 windows must be at most 0.03. The maximum absolute gap in full-course bucket shares must be at most 0.015. Mean recipient-to-donor length overlap must be at least 0.97 and mean total variation in bucket and task frequencies at most 0.03. Use full-precision values for all checks.

## What counts as a landing

Cross integer height 21–24, initial velocity −4 through +1 and fuel 0–24. Retain all 394 feasible starts found by the original minimum-fuel recurrence and a separate exact-state search. No historical duplicate can be removed from this grid. At fuel slack cutoffs 14, 9, 5 and 2 the five widths are 58, 120, 96, 72 and 48. Both arms see identical ordered lists. Reset height, velocity, fuel and the 24-step clock for each flight.

Choose thrust among 0, 1 and 2 at a cost equal to thrust with no fuel overdraft. Subtract the cost, increase velocity by thrust minus one and add the updated velocity to height. On first contact at or below zero, clip height to zero. A speed at least −1 gives a soft landing. Otherwise the craft crashes. Next check escape above 40, then timeout on tick 24.

Use the `both` rule. Run 012, 021, 102, 120, 201 and 210 in this order. Hold each priority fixed until that flight ends. A unique legal maximizer is mandatory. Choose the first legal maximizer on a tie. If a row is absent in a complete policy, choose the first legal thrust. Query every newly reached state after a divergence. Never use viability, a different order or a saved action suffix to steer the learner. Missing information, an invalid stored mask, a damaged frame or an unknown identity cannot be scored as an absent row, a failure or a tie.

**Hand check.** At (24, −4, 10) let 1 and 2 tie for highest value. Give the following six visited states unique preferences for 0, 1, 2, 2, 2 and 2. The sequence 1012222 lands exactly on (0, −1, 0). Taking 2 first reaches (21, −3, 8), which needs at least 9 fuel. The successful orders are 012, 102 and 120. This gives a bit mask of 13 and an all-six score of zero. Changing only the second choice on the good path to 1 reaches (16, −4, 8), also requiring 9 fuel. The irreversible loss then occurs on the second action. See the [executable example](../tools/altitude_pilot.py).

## Estimation and decision

At a fixed student and launch set bit j for success under order j, starting at bit zero. Score one only for mask 63. There are 283,680 positions per arm and 1,702,080 flights per arm. For each student average the binary scores within each bucket, then average the five bucket rates. Average those rates over the 20 students and finally over the 36 splits. Pair the same positions before aggregation. The least common multiple is 41,760. One successful position contributes 720, 348, 435, 580 or 870 integer units in B1 through B5. Each split has denominator 4,176,000 and the full panel 150,336,000. Report both rates as percentages and their difference in percentage points. The raw slot fraction has different weights.

On a single CPython `Random(2612281149)` stream call `choices(range(36), k=36)` 64,000 times. Each draw samples entire paired splits with replacement, retaining every student, dyad and launch in the chosen split. Reuse the exact 033 draw index digest. Sort signed integer totals and divide the zero-based order statistics 1,599 and 62,400 by the full denominator. Use no interpolation or rounding tolerance for signs. The nominal 95% interval describes variability of the existing split assignments and students on this fixed grid. It is approximate with 36 splits. It does not sample physical coordinates or students independently.

| Evidence | Interpretation |
|---|---|
| Practice passes, lower endpoint strictly positive and at least 27 live wins | The advantage is supported at these heights for NH |
| Practice passes, upper endpoint strictly negative and at least 27 losses | The evidence supports the reverse direction |
| One-sided interval without the required breadth | Directional mean only. The joint criterion fails |
| Either endpoint touches zero or the interval spans zero | Insufficient evidence for direction |
| All split differences identical | Report a degenerate point interval, flag the absence of variation and keep the same exact rule. An all-zero panel has 36 ties and no direction |
| Practice failure, inconsistent evidence, empty bucket, missing split or exhausted required resources | Report the specific failure. No formal high estimate from partial or invalid data |

Report low absolute success and unsupported results. No exploratory statistic, favored subgroup or substitute endpoint can change this decision.

## Failure accounting and descriptive tests

For every actual failed flight, find the first action leaving a solvable state for a failure terminal or an unsolvable successor at the **remaining** fuel and time. A successful terminal always counts as viable, even on the last tick. Continue the original policy to its observed end. A failed flight must have exactly one first loss, a successful flight none. Check the result independently against reverse search.

A student and start carry 60 mass units per arm. For an all-six success assign all 60 to success. If k orders fail, allocate 60/k to each of their first losses. Retain cases where neither arm succeeds under all six. They contribute 60 failure units on each side and cancel in the total, even if the reasons differ. For every classification, weight these units by the original integer bucket weights and require success plus failures to equal 60 times the full denominator. Peer failure minus live failure must reproduce live success minus peer success. Display counts of orders and positions separately.

Distinguish first and later loss, empty rows, tied maxima and unique maxima. Count exact pre-action states visited during charged practice, cases where only the same 089 row was trained and cases with no row. Do this separately at launch and at the loss. Never count a terminal successor or an uncharged next action as practice. Exposure is measured after training and cannot identify a causal effect.

Report the original, bridge and high bands separately for these NH students. Repeat the validation in historical SH with its own 720 students, masks and old controls. Keep all SH estimates separate. Within each height, pool the available held positions **within** each bucket and average the five rates equally. Report the number of starts on which no student, some students or all students pass, by arm. For fuel-specific summaries condition the original design weights on fuel. The [diagnostic specification](../configs/altitude-diagnostics.json) lists all omissions, intervals and example selection rules. For each omission restore the affected bucket weights. Label any empty-cell comparison unavailable. After dropping a whole bucket use four equal weights. Treat omission results only as sensitivity checks.

Further intervention, learning-curve, attainable-coverage, concentration or uncertainty analyses remain exploratory. Label their timing and inputs. Replaying a different first-loss action or changing how absent rows are handled changes the policy and cannot count toward the original result.

## Evidence and recovery budget

Use one CPU job and one numerical thread. Check the project lock, root stop signal and time boundary. The working limit per computational batch is 145 seconds, with a target below 150 seconds. Use a 900 MiB memory guard. No cloud compute. Retain the 65,000,000-byte four-digit cap and 235,929,600-byte incremental cap since 013. The audited opening costs are 64,997,993 and 227,932,966 bytes.

The largest split-arm bucket has 20 × 120 = 2,400 positions. Store 360 unweighted counts in 720 bytes, big-endian unsigned 16-bit. Nine result blocks each contain four complete splits, one ordered trajectory digest and one chain checksum. Six prior evidence blocks each verify six splits. Three 36-byte records identify the program, practice verification and final index. Total 1,596 bytes. With one interrupted prefix and one temporary write of up to 144 bytes each the bound is 1,884 bytes. The four-digit margin at that bound is 123 bytes.

Use only consecutive validated blocks. Never overwrite a completed block. Recompute an interrupted block from the same inputs. Reuse a complete matching temporary file. Preserve evidence of an incomplete write and reject conflicting bytes. Recheck pooled practice from the first split if that in-memory pass is interrupted. Derived tables and replay illustrations are reproducible from the previous archive, the 1151 records and the verified code. Do not hide raw policies or unaggregated score matrices in other directories. Keep total new products below 250,000,000 bytes, including staging, retries, extraction and verification copies.
