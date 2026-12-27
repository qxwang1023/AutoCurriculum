# What changes after the first divergent action?

This is a **post hoc mechanism check** of the same final SH and SC flights. Before defining it we knew the registered differences, the isolated first changes, and the preview counts, including 315 changes requiring two overrides. The prior diagnostic compared three paths per departure. It can miss a temporary change in the binary landing result if later choices restore the initial outcome. No new students, policies, comparison rules, tests or thresholds enter the recommendation.

## Switch back to 012 at each possible point

For each recorded departure replay the whole alternative flight from launch. At each state on that path compare the actual thrust with the thrust that 012 would take **on that state**. Mark only ticks where they differ. If there are m marks, compute m + 1 landing indicators. Indicator j follows the changed priority through the jth mark, then returns to 012 for all remaining states. Indicator zero is the initial 012 result. The prefix runs along the alternative path, so the state, remaining time and fuel at the switch are well defined. The old action tape cannot supply a suffix.

The first and final indicators must equal the archived 012 and changed outcomes. Indicator one must give the isolated first change. The difference of successive indicators is the signed change attributable to taking that next action, conditional on earlier decisions already having changed. These differences telescope. Count increases, decreases, reversals within a prefix series and changes that later disappear. Tabulate the type of row at each mark, the first mark where a landing result changes and the last such mark. The type of the initial departure need not be the type of the decisive action.

Within each contrast report exact contributions by mark number with the original weights. All unaltered flights contribute zero. SH has 36 partitions, 20 students and five equally weighted buckets. SC has 16 partitions and six students, and its two single-launch results are tabulated separately. For a same-student joint event, apply the prefix length separately to each launch, clamping to the last mark if necessary. Never add prefix contributions to the factorial or first-trigger decompositions.

## Check short explanations without a shortest-path algorithm

For a change of landing status, exhaust the possible **single** overrides on the original 012 path. At a valid override use only the alternative action available under the designated rule, then follow 012 again. Count how many single interventions suffice and verify the earliest certificate. For the reported two-override cases, exhaust the second overrides on each newly reached path in the same way. Check the earliest pair, its masks, its states and whether every shortest explanation requires the original first divergence. If a shorter explanation works or the report's witness is inconsistent, withhold the affected minimality claim and keep the discrepancy.

The inputs are the compiled event list, stored receipts, archived policies and starts. A second reconstruction sweeps actual time cutoffs from zero to 24, independent of mark number. It must recover the same prefix results. Verify exact totals and split signs against the sealed stage, keep the original denominators and check all endpoints with no changes. Time only the designated first dyads of SC01 and SH01. Obey the project lock, local memory, time, storage and stop constraints. Keep summaries in the validation log without another raw archive.

## Endpoint results

The 1,278,384 arm-specific launches contain 22,774 departures under the 15 nonbaseline assignments. Separate assignments on one launch count separately. We counted 32,590 changed decisions relative to 012 on the reached state. In 7,316 departures, that happened more than once. All prefix outcomes kept the same binary result in 8,057 departures. All 14,717 flips went from landing to failure. No series showed a temporary flip or a return to a landing. This descriptive result concerns the specified priorities at step 40,000 only.

The first mark was sufficient on 14,402 changed outcomes. The second mark was necessary in the other 315, with a different type of evidence on the second mark in 143. The exhaustive search found exactly one shortest certificate in 14,663 flips. A further 54 had two one-action certificates. In those cases the first divergence works but is unnecessary, since a later alternative on the original path also works on its own.

| Order | Contribution of the first mark to the change in 1127 − peer, pp | Contribution of the second, pp | Third through sixth, pp |
|---|---:|---:|---:|
| 012 | 0 | 0 | 0 |
| 021 | 0 | 0 | 0 |
| 102 | −0.008999701 | −0.002126385 | 0 |
| 120 | −0.010587002 | −0.000284516 | 0 |
| 201 | −0.012174304 | 0 | 0 |
| 210 | −0.011380653 | 0 | 0 |

With joint 201 on 089, 372 of 385 departures with 1127 and 357 of 490 with the peer schedule lost a landing. Each loss was already produced by the first different thrust. The later net zero for this pair cannot be explained by offsetting successes and failures. With joint 102, 31 losses in the live arm and 29 in the peer arm require both switches. The table retains the original bucket weights.

For the separate map contrast at joint 102, the first switch contributes −0.061111111 pp. The second contributes +0.017325547 pp. The latter is positive because of **more losses on 089**. It does not indicate a rescued landing on 1104. There were no second-switch losses on 1104 and 31 on 089 under this rule.

Review the [two-switch SH05 flight](../report/orders.html?lang=en#split=SH05&arm=live&seed=5331806928&b=4&i=2&frame=20&scope=both&order=102). Changing the first missing-row choice leads to a fresh three-way tie. Returning immediately to 012 would allow a landing. Giving priority to 1 at that tie loses it. This is one reason a waiver only at the first step and a whole-flight rule can differ.

## Independent check

The launch-by-launch reference and the viewer's suffix calculation agreed on all 32,590 changed decisions, including the new physical states, masks, selected and original actions and post-prefix outcomes. A separate digest checked all 994 original failures across the evaluated SH and SC arms, including first irrecoverable steps and any fresh-choice witnesses. The page run covered 408 dyads, 3,792 arm enrollments and 20,454,144 condition results, counting 012 once per launch along with 15 nonbaseline tests.

```powershell
python tools/orders_prefixes.py --pilot
python tools/orders_prefixes.py --detail --minutes 40
python tools/orders_node.py --minutes 120 page --stage endpoint --prefix-digest 638d1ad168e1408ac05b780a7b65f72a10032f6a11cc305bf9790f1c63c7f602 --failure-digest 7573b0589870a9e3edec0611c39490bd1ce31a1b27f7b6917f8cd5203d2cf733
```
