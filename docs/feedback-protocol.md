# Does the course need to respond to this student?

Prospective registration for a new experiment after [042](matched-protocol.md). Earlier results are historical. The previous test could not separate 031 from a time profile of its practice. This study changes **which starting condition is assigned inside a bucket**. It separately tests whether a fuel representation reduces harmful action preferences. No previous confirmation pool or score enters selection. The [registration](../configs/feedback.json) and the three assignment lists per partition are published before pilot training.

## Independent assignments and roles

Use CPython Random with seed 20261223044 to sample without replacement from [100000000, 900000000). Take the first 38 integers for stratified partitions in order E01–05, F01–04, G01–05, T01–24. Allocate the remaining 286 consecutively as paired student seeds in that order. This range is disjoint from the earlier experiments. Reuse the unchanged stratifier. Each partition has 1,072 training, 355 development and 355 sealed initial conditions out of the same finite set of 1,782. These lists are disjoint within a partition. Independently shuffled partitions can overlap. Intermediate states can include a held-out start. The separate high-start check keeps the 415 feasible starts at heights 17–20.

The pilot uses only E01 and two different seeds. Use E development probes for iterative design. F and G use their own development probes once for ranking, **never sealed starts**. Freeze finalists before training on each panel. T is reserved for the single confirmation. No interim T result can change the recipe, roster, gate or statistic. Do not replace a seed or report an incomplete roster as confirmation.

## One training contract

Use 40,000 actual transitions per student, including every retry and the censored last flight. No free tests or teacher probes. Keep the same observation coordinates, legal thrusts, one-step Q-learning, terminal rewards, zero initialization, exploration by interaction time, greedy fuel-conserving tie break and student settings as 042. Only the grouping of visible fuel may change in the representation experiment. No optimal policy, minimum-fuel solver, oracle label, evaluation feedback, other student's Q values or unobserved task state is available to the learner or the live teacher. Adaptive choices may use the clock, bucket sizes and this student's own completed training logs including visited origins, actions, exploration and outcomes. Reserve at least 10% probability of a fresh uniform draw inside the selected bucket for the live policy. All curriculum arms with the new encoding share that encoding.

Use the 20 five-bucket probability vectors from the frozen 042 matched policy, directly from the registered file digest. They were fitted from 24 development logs of 031 at a historical cost of 960,000 interactions. Use the window containing the start of a lesson, each covering 2,000 transitions. This probability table is fixed for this study. Clock, legacy and live draw buckets with these probabilities, using independent random draws from the same paired stream. Their within-bucket uniform proposals use a separate stream for each bucket and advance even when the live teacher substitutes a review. The pilot maps its shorter budget proportionally to the same table. No recalibration.

Arrange adjacent seeds in a partition into dyads. Pair each student's exploration stream by seed across all methods. The two students have independent exploration. Share the teacher and assignment random streams within each dyad, derived from its first seed with independent role tags. No policy sees the other student's exploration. Inference treats the **whole partition** as one replicate, keeping dyads intact.

## Seven confirmation arms

|Arm|Fuel|Teaching rule|
|---|---|---|
|legacy|013 partial|Frozen 042 time profile with uniform draws inside each bucket|
|clock|Selected|Same fixed profile and draws as legacy|
|live|Selected|Same bucket profile, training-log feedback within buckets|
|yoked|Selected|Fixed peer curriculum, described below|
|cycle|Selected|Fixed profile with shuffled cycles without replacement inside each bucket|
|uniform|Selected|Uniform buckets and uniform draws inside buckets|
|reference|013 partial|031 with the same parameters and clock as in 041|

The main control for personalization is a **reciprocal yoked pair**. Finish both live runs in a dyad before starting either recipient. For each recipient freeze its partner's complete ordered list of training bucket and start indices, including the last draw. Use exactly that sequence, beginning at index zero. Never read the donor's outcomes during replay. Stop at 40,000 actual interactions even if part of the list remains. If exhausted, repeat the donor's last up to 256 entries in their original order until the budget is used. There is no adjustment for success, length or observed recipient state. Audit every consumed index, including any tail. Donors are live students already counted in the experiment. Producing a new such fixed tape independently costs a donor run. It is a diagnostic control, not a free off-the-shelf schedule.

## Exposure gates

Charge each draw to the window containing its start. Split training transitions at exact window boundaries. For each contrast of live with clock or yoked, separately for draws and steps, average student proportions within each window and calculate total variation (half L1) between the two five-component mean vectors. Require the average over windows to be at most 0.03 and the largest absolute difference in whole-run mean bucket proportions to be at most 0.015. These are four checks per contrast. Report the gaps even if they fail.

For the yoked contrast additionally require exact prefix and tail agreement for every donor–recipient pair, mean common-length fraction min(n,m)/max(n,m) at least 0.97 and mean total variation between their empirical distributions over individual training starts at most 0.03. Use every pair with equal weight. Report both truncated and padded runs. These rules bound residual differences arising from flight duration. They do not assume identical flight lengths, trajectories or time spent in individual states. Report within-window and full-run mismatch diagnostics. A failed gate prevents a matched claim for that contrast.

## Development and choice before confirmation

1. Measure the old partial profile baseline on E. Try at most ten new fuel representations on E, one change per recorded design. For each use the clock policy. Score fuel by (area + 2 × end − strict) / 4. Rank the new encodings by decreasing score. Send the best three, or all if fewer, with the unchanged legacy reference to F. Choose the highest-scoring **new** encoding there, even if disappointing. The legacy reference remains in confirmation. No new change to fuel after F.
2. With that representation, test at most sixteen within-bucket feedback candidates on E. For each compare live, its own yoked list and the common clock control. A candidate's score uses four mean contrasts of live against yoked and clock on area and end. Take half the smallest contrast plus half their arithmetic mean. Rank candidates satisfying both exposure gates ahead of those that fail, then by decreasing score. Freeze up to three leaders for G with the same controls. Apply the same rule on G alone to choose one. If no candidate clears the gates, keep the highest score and disclose the failure. On either panel break ties by the smaller numeric design ID.
3. Retain every attempted design, including negative evidence. A non-improving series of three triggers diagnosis, ablation or robustness checks before any further design. Freeze the winner, all arms, scoring and analysis before T training. Confirm each training identity and replay the training decisions, action histories, terminal flags, budget and all checkpoint hashes before locking the full roster. Then score stored snapshots offline once. Save outcomes and resume by validating completed files. No tuning on confirmation scores.

## Predeclared tests

At steps 0, 2000, …, 40000 score greedy success on the same held-out conditions. End is the final unweighted mean of five within-bucket rates. Area is trapezoidal integration of these macro rates divided by 40,000. For each failed final flight find the first action after which no soft landing remains possible within the remaining horizon. Use reachability for diagnosis only. A **strict error** requires a trained row with a unique legal maximum on that action. Separate absent rows and tied maxima. Strict is the five-bucket macro rate of strict errors over **all** starts, avoiding selection on the number of failures. Report counts and the other categories as well. Use exact rational values for signs of paired differences.

All six primary contrasts are oriented so positive favors the proposed change.

- Live minus yoked on area and end measures the contribution of responding to one's own training history.
- Live minus clock on area and end measures improvement over the transferable fixed time profile.
- Legacy minus clock on strict errors and clock minus legacy on end test whether fuel grouping reduces confident mistakes and improves success under a fixed policy.

For each contrast average the eight unrounded paired differences per partition, then the 24 partition values equally. With a shared stream of 24,000 draws of 24 partition indices with replacement via Random(2312081).choices, use zero-based order statistics 100 and 23900 for two-sided 99.1667% Bonferroni percentile intervals across six tests. A stable gain requires a positive adjusted lower bound and at least 18 positive partition means. Reverse the rule for losses. A claim about a pair of endpoints requires both. A full feedback advantage requires **both** matched controls, **both** endpoints and **all** corresponding exposure checks. A difference from clock alone cannot establish a benefit of personal feedback. Inconclusive differences are not equivalence. The bootstrap is approximate in this finite world.

Use indices 600 and 23400 for descriptive 95% intervals. Also report B5, worst bucket, mean end drop from each bucket's peak, first of three consecutive checks at or above 80% (report the confirming step and unreached count), transfer, training success, lesson lengths, exposure, wall costs and variation across partitions. The cycle, uniform and 031 comparisons are context. Do not use them to replace a failed primary comparison. Preserve the previous studies and their original conclusions unchanged.
