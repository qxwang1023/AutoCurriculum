# Can feedback improve a course without losing coverage?

Prospective follow-up to [081](feedback-protocol.md). The [earlier results](../report/feedback_intervals.csv) remain a separate family, including the loss to the fixed time profile on final success. The failure of 068 motivates a new study. This protocol and all new launch lists precede any new training. No candidate sees T or R outcomes during development. Do not pool the two studies for a claim, replace a negative result or select among confirmation panels.

## New random draws

Use [the registered generator](../configs/practice.json) with CPython Random.sample on the stated range of integers. Take the first 56 numbers for partition seeds in panel order and the remaining 448 as paired student seeds in that order. Use the original stratifier to split the same 1,782 feasible starts into 1,072 training, 355 development and 355 held-out conditions. They are disjoint within each partition. Independent reassignments can contain the same start and trajectories can reach a held-out condition. Preserve the same 415 higher starts as a descriptive check.

|Panel|Partitions|Seeds per partition|Purpose|
|---|---:|---:|---|
|U|6|8|Development probes, error analysis, one-factor variants|
|W|6|8|One fuel ranking using development probes|
|Y|8|8|One teacher ranking using development probes|
|R|36|8|Single offline confirmation after roster lock|

The 083 pilot is the first paired batch of U. Use it to validate timings, storage and replay before scaling up. U includes the original 013 fuel profile, grouping 048 and the previous 068 teacher with its peer tape. U, W and Y are never scored on their sealed pools. Include all attempts and all registered seeds. An interrupted run can be continued. Insufficient resources or a stop request produces an incomplete study, never a smaller confirmation.

## Training contract

Keep the 081 student, clock probability table, role-separated streams, terminal rewards, tie-breaking, legal actions, dyads and **40,000 paid interactions per student**. The clock table is already frozen. Its original construction used 960,000 training steps. No free probes or extra lessons. All methods use the same timing for exploration. Each step is charged even on a censored last flight. Proposals come from a per-bucket stream that advances even on replacement. Partners share the proposal, gate and bucket streams, with independent student exploration. Pair all methods by student seed.

Analyze the following **five arms** on R.

- Legacy uses the time profile with 013 fuel grouping.
- Baseline uses the same time profile with 048 fuel grouping.
- Challenger uses the same time profile with the fuel mapping selected on W.
- Live and yoked use the same grouping as the selected clock control. The name clock is an alias for baseline or challenger decided on W. It never denotes a sixth arm.
- Live uses the same bucket probabilities, adapting only the choice of a training start inside a bucket. The teacher can see bucket sizes, opaque training indices, time and its own preceding completed lessons, including actual start coordinates, visited states, thrusts, exploration flags and outcomes. It cannot inspect the student table, predict with a solver, see unseen start coordinates, use probes or transfer another student's values. It must reserve at least a 10% chance of the ordinary uniform proposal. A new mapping may use height, speed and available fuel only. It must preserve legal-action boundaries. No solver labels, optimal moves or demonstrations reach the student.
- Yoked uses the same reciprocal assignment as [081](feedback-protocol.md). Take the partner's ordered live tape, stop at the recipient's budget, and cycle the last up to 256 entries in order if more lessons are needed. Donor training is already counted. Creating a new tape independently would cost one additional student.

## Independent selection

Keep each design file with a parent, change and falsifiable expectation. Use one principal change per trial. Preserve unfavorable trials. After three non-improving changes, inspect failures, ablations or robustness before attempting a different mechanism. For development batches, retain enough information for deterministic training replay, including exact digests of the ordered histories, all Q checkpoints, per-window integer counts, all probe flags and the endpoint error rows. Development histories can be regenerated from the design and seeds. Preserve full ordered training histories and offline scores for R. Do not import precomputed test outcomes into training.

1. Compare up to ten new fuel representations on U under the same time profile. Rank by (area + 2 × end − strict) / 4 using exact values. Send the three highest-scoring new mappings, or all if fewer, to W with baseline. The highest-scoring new representation on W becomes challenger. Use challenger as the clock and teacher representation only if its W score exceeds baseline's, its final success is at least baseline's and its strict error rate is lower. Otherwise use baseline. Both fixed arms remain in R regardless of selection.
2. Try up to eighteen new live rules on U, each paired with its own yoked group and the common clock student. Use four paired differences, live minus yoked and live minus clock, each on area and end. For each difference compute its mean over students and the mean of the smallest three **partition** differences. Form the component as three quarters of the first mean plus one quarter of the second. Score a rule by the average of its smallest component and the mean of its four components. The lower-partition term penalizes fragile averages. Rank rules passing both exposure checks first, then by decreasing score. Resolve any exact ties by smaller numeric ID, for both fuel and teacher rankings.
3. Send the top three new teachers, or all if fewer, to Y. Include their own peer schedules and one shared clock group. Use the same rule on Y alone to choose one live teacher. The old 068 serves solely as a development reference. Preserve and flag a failure if no candidate clears the exposure checks. Freeze the roster, designs, analysis and source hashes before R. Audit the saved actions, choices, budgets and all checksums and commit the training lock before scoring. No interim R access for tuning.

## Confirmation gates

Keep the same bounds as 081. Charge draws to their launch window and apportion steps across exact 2,000-step boundaries. For each live comparison with clock and with yoked, compare mean student shares over five buckets, separately for draws and interactions. The average total variation over the 20 windows must be at most 3%, with a largest absolute whole-run bucket gap at most 1.5 percentage points. Yoked must follow each exact prefix and any repeated tail. Mean common length divided by the longer length must reach 97% and mean total variation by individual launch must be at most 3%. Report mismatches and padding. If a gate fails, no matched claim is permitted. Neither the procedure nor its checks guarantee identical state-visit distributions.

Use the same [endpoint definitions](feedback-protocol.md) as before. Area integrates 21 greedily scored, equal-bucket success rates over 0 to 40,000 steps and divides by 40,000. End uses the last of those rates. Strict counts the first irreversible error only when a trained row uniquely prefers the chosen legal move. Its denominator includes all starts with equal bucket weights. Report unvisited and tied choices separately. Also report B5, worst bucket, mean decline from per-bucket peak, three consecutive checks at 80% including nonattainers, transfer, training outcomes and costs.

The eight oriented tests are live minus yoked and live minus clock on area and end, legacy minus baseline on strict and baseline minus legacy on end, baseline minus challenger on strict and challenger minus baseline on end. Do not change this family if a rule loses. Average unrounded differences across eight students per partition and weight all 36 partitions equally. Resample whole partitions with replacement using the same 32,000 draws of 36 indices from Random(2312121).choices for all endpoints. Use exact rational differences for signs. Use zero-based sorted indices 100 and 31900 for Bonferroni-adjusted 99.375% percentile intervals. Indices 800 and 31200 are descriptive 95% limits. A stable gain needs a positive adjusted lower bound and at least 27 positive partitions. Reverse for a stable loss. A joint claim requires both endpoints. A full feedback claim requires all four teacher tests and both exposure checks. Inconclusive contrasts do not establish equivalence. Other analyses are descriptive.
