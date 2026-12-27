# What makes a failure impossible to rescue by changing priority?

This is a post hoc check prompted by the [fresh-choice table](orders-fresh-results.md). We know that neither primary arm had a recoverable 012 loss at the 13 archived checkpoints from 16,000 through 40,000 steps. We know that 1127 had four such losses at 14,000 and its peer had four at 12,000. At the terminal checkpoint all observed departures that changed the binary result took a successful 012 flight to failure. We have not classified the first irreversible steps of all 012 failures by eligible alternatives or identified the cases at those two early boundaries.

Use the same SH starts, students and frozen 089 policies of the registered primary arms. Check every 012 failure at each checkpoint from 12,000 through 40,000 inclusive. At the terminal checkpoint also check the fixed schedule, 1023 on 089, and 1127 on 1104. Keep the two terminal SC starts separate, with the original 089 and 1104 policies. Include ties and failures of all kinds. Use the original archived 012 flag for enrollment of these failure diagnostics and account for every original student and start in their denominators. The shifted-fuel populations have their own table. There is no new training, outcome selection, test, or threshold.

1. **Did the original flight have an alternative under the policy?** Independently propagate Boolean reachability over eligible choices only, from the recorded start for 24 decisions with the actual fuel. Use no external physical feasibility filter in this computation. An allocated row describes exactly its maximizing set. On a missing row use all affordable actions. Check existence against the nonzero-probability counts from the [separate exact analysis](orders-fresh-history.md). Evaluate the six full common priorities on each 012 failure and check the archived group counts and every available endpoint mask. A failure can have a winning sequence of eligible choices that no whole order follows.
2. **Which decision first removes physical reachability?** Only after the policy calculations, scan each failed 012 path. Find its first move from a physically landable state to one that cannot land within the remaining time and fuel. Compare a direct finite search to a second check using permitted touchdown durations. Record how many maximizers were eligible at the loss and whether any *eligible* alternative still had a physically safe continuation. All affordable actions can be physically assessed. Never execute a lower-ranked action as a policy choice and never use this assessment to alter any decision.
3. For the two last nonzero checkpoints shown above, enumerate all eight recoverable failures, including the launch, student, first divergence, row and a shortest successful sequence of departures from 012. Minimize the number of different decisions along the actual new flight, breaking ties by the earliest list of tick and thrust pairs. An eligibility-only search is a diagnostic on the support of the previously specified uniform lottery. It cannot replace a common rule. Verify the certificate by direct replay and, where possible, link to the earliest of the six common orders that lands. Distinguish a different first action from a different action at the first loss, and avoid claiming that an example explains an aggregate effect.

Read the original histories by dyad, pilot on the first SH01 and SC01 dyads, retain the same guards. Verify the early counts against the time-series receipts and keep zero and unavailable cases distinct. Preserve all raw evidence in place. Only add reproducible checks and explanatory examples.

## Results on the original 012 paths

The [forward search](../tools/orders_rescues.py) checked 8,435,184 positions. This is 15 checkpoints for two SH arms and one checkpoint for three others at 255,600 each, plus two SC starts in two arms at 96 each. The 12,705 failures comprise 11,711 before the terminal checkpoint and 994 at the endpoint. All counts below are unweighted positions, with repeated students and repeated starts. Percentages in the main comparison use the original five equal bucket weights.

| Panel and arm at 40,000 | 012 failures | Lost on first action | Unique at first loss | Tied at first loss | Multiple choices somewhere on failed flight | Recoverable |
|---|---:|---:|---:|---:|---:|---:|
| SH 1127 on 089 | 45 | 43 | 45 | 0 | 22 | 0 |
| SH peer on 089 | 235 | 229 | 235 | 0 | 157 | 0 |
| SH fixed on 089 | 471 | 465 | 471 | 0 | 289 | 0 |
| SH 1023 on 089 | 207 | 207 | 207 | 0 | 143 | 0 |
| SH 1127 on 1104 | 13 | 12 | 10 | 3 | 9 | 0 |
| SC 1127 on 089, height 15 | 22 | 22 | 22 | 0 | 19 | 0 |
| SC 1127 on 1104, height 15 | 1 | 1 | 0 | 1 | 1 | 0 |

The two height-14 SC rows have 96/96 landings each. No endpoint failure had a choice strictly **before** its first loss of physical reachability. No endpoint failure first lost reachability on a missing row. In four tied cases under 1104, all the eligible thrusts at that step led to states without a physical landing. All 640 endpoint failures with some flexibility are therefore accounted for. A late tie can be real and yet unable to influence the outcome.

From 16,000 to 40,000 steps, the first irreversible 012 decision was unique on every SH primary-arm failure. At 16,000 and 18,000 there were still four and two failed positions respectively with an earlier choice, none recoverable. From 20,000 onward every such earlier choice count was also zero at the saved checkpoints. At 12,000, 1127 had 12 recoverable 012 failures. At 14,000 it had four. Its peer had four and then zero. In every recoverable case in this window at least one whole order landed.

## The eight last recoveries

These eight positions belong to **two** students. Every start has height 13 and velocity −4. Fuel distinguishes the starts. An existing first row has mask 7, so the eligible thrusts are 0, 1 and 2. The physical continuations begin with either 1 or 2. The original 012 flight loses that opportunity immediately. At all eight, changing only step 1 from 0 to 1 and then using 012 succeeds. The first successful whole order in the fixed list is 102. All four nonzero-first orders land and both zero-first orders fail. The probability under fresh draws is exactly 2/3 on each of these eight positions. The equality with four of six whole orders holds locally.

| Arm | Checkpoint | Partition | Student | Bucket and zero-based index, followed by fuel |
|---|---:|---|---:|---|
| 1127 on 089 | 14,000 | SH15 | 6147836236 | B1[92] 23, B3[54] 14, B3[55] 15, B5[26] 9 |
| Peer on 089 | 12,000 | SH12 | 5573785749 | B2[62] 20, B3[52] 13, B4[38] 12, B5[25] 8 |

Open [the viewer](../report/orders.html?lang=en) and expand **Inspect the last recoverable losses in each arm**. The links come from `fresh_history.rescues`. The builder uses the split receipts to identify the latest frame per arm, queries the original failure flags and re-evaluates eligible choices at those starts. It requires the number of qualifying cases to agree in every contributing split. The browser trace includes the first lost state, the eligible alternatives, all six outcomes and the minimal changes in `uniform.opposite`. Feasibility is checked after the flight.
