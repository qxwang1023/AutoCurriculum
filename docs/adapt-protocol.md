# Preregistered tests of feedback and fuel grouping

[Plan](../configs/adapt.json) · [Previous experiment](precision-protocol.md) · [Reference student](../runs/123/config.json)

## Questions and populations

Can a rule using completed training flights beat its own exchanged lesson sequence at the **last** checkpoint as well as over the learning curve? Can changing just the mapping from visible fuel to a table row reduce high-confidence mistakes on new initial conditions? Does feedback still help after the mapping changes? The earlier T, R and Z panels stay closed. Their conclusions stand separately. No student, assignment or observation will move across panels.

Use CPython Random.sample with the plan's seed and range. Take the first 58 draws for stratified partitions, then consecutive student seeds in declaration order. Within each partition use the same finite population and bucket definitions. Training, development and sealed starts are disjoint lists of 1,072, 355 and 355. Training may visit any of these states in flight. Different partitions resample the same finite population. They are independent randomizations, not disjoint worlds. No rejection based on scores or on the presence of a particular launch. A separate endpoint check uses all 415 higher starts. Preserve every assigned seed. Never substitute a new set for a weak result.

|Block|Partitions|Paired seeds per partition|Use|
|---|---:|---:|---|
|LD|6|8|Design and inspect failures on fixed development probes|
|LF|8|8|One independent ranking of the shortlisted fuel maps|
|LT|8|8|One independent ranking of the shortlisted teachers on 089|
|LH|36|32|Sealed confirmation only|

## Development rules

Keep the clock from 123, the original integer environment, rewards, legal actions, tie breaking, learning parameters and checkpoint grid. Charge exactly 40,000 training steps per student, zero extra probes. Use all 21 greedy checkpoints at steps 0 through 40,000 with stride 2,000. Ignore incomplete final flights for success, charge their actions. Adjacent students share assignment randomness but explore independently. Use the same ordered roster for each arm. Every peer takes the other partner's **live** sequence in order, truncating it at budget or cycling the last 256 draws. Generating a donor separately would cost another 40,000 interactions. No control reads its recipient's outcomes to choose lessons.

Register splits, roles, evaluation criteria and selection rules before the first LD training. Hash every candidate specification and its implementation before that candidate's first run. The first two LD students are also the small pilot and restart test. Start with 089 under the fixed profile, 106 on 089 and its peer. Fuel trials change only the map, keeping the fixed profile. Teacher trials keep 089 and the same bucket profile, replacing only the selection of the starting ID within that bucket. Candidate logic may adapt to LD findings. Record individual hypotheses, parents, changes and unsuccessful trials. After three successive trials without improvement, switch to diagnostics, ablations or robustness checks. No requirement to fill the ID ranges. A fuel map can use height, velocity and remaining fuel, never a solver, launch identity or a table of winning actions. Any fitting data must come solely from completed LD training. Teachers see only completed training logs and anonymous candidate IDs. No unplayed transitions, access to the student's Q table, forward search or evaluation data.

Rank using unrounded fractions. Rank each new fuel map by the equal-partition mean of end minus strict error rate plus one quarter of area. Rank new teachers first by passing both practice gates, then by the smaller of two scores against their own reciprocal peer and the fixed clock. For each comparator take 0.60 times mean end difference, 0.30 times mean area difference and 0.10 times mean end difference in the worst two partitions. Use smaller run number to break exact ties. All differences pair on partition and student. All rates weight the five buckets equally. Shortlist the top three distinct new maps and top three distinct new teachers on LD, or all available if fewer. Freeze each shortlist before its validation. Recompute the same ranking from scratch on LF or LT respectively. Include the corresponding reference arms for context, keep them outside the challenger ranking. Select exactly one challenger in each category even if validation is negative. No further tuning, re-ranking, varying the budget or reading LH development scores. A negative challenger is evidence against the change. Retain the previous recommendation unless an appropriate confirmation comparison succeeds.

## Confirmatory arms and gates

The [plan](../configs/adapt.json) names all twelve primary comparisons. Freeze the winning configurations, training, auditing, scoring and inference code before LH. Train all 8,064 students in 576 dyads of fourteen runs each, 322,560,000 paid steps. Inspect complete training events with a separate implementation and checkpoint digests. Save all greedy maximizers, including ties and unvisited rows, plus regeneration hashes. Lock and commit the complete inventory before scoring LH offline once. Retain per-start binary observations, all B5 flight commands at every checkpoint, endpoint irreversible errors and descriptive transfer results. Summaries must use saved observations. No early selection or enrollment changes. If interrupted, resume missing atomic batches. An incomplete panel stays incomplete.

|Arm|Fuel|Lesson rule|
|---|---|---|
|clock|089|Fixed bucket profile, uniform within bucket|
|bridge|089|106, recorded successor then coast count|
|live|089|LT winner|
|peer|089|Other live student's sequence|
|cut|LF winner|Fixed bucket profile, uniform within bucket|
|joint|LF winner|LT winner with the new row mapping|
|shadow|LF winner|Other joint student's sequence|

For each teacher comparison check both lesson and paid-step shares. Require the mean total variation across the twenty windows to be at most 3% and the largest whole-run bucket gap at most 1.5 percentage points in both units. Peer schedules must additionally pass the exact prefix and tail audit, mean common fraction of the longer tape at least 97%, mean individual-task total variation at most 3%. Gates use the whole panel. Report individual partitions too, keeping every one. Equal steps and similar exposure do not ensure identical paths.

The primary teacher comparisons are live against peer, clock and bridge, and joint against shadow and cut. Each needs its exposure gate, normalized trapezoidal area and final macro success. Claim independent feedback for a given map only if both peer and fixed comparisons pass on both metrics. A gain over 106 needs its own two tests. For fuel compare fixed cut to fixed clock on end, and reverse the subtraction for strict error rate. Require both to improve for a fuel gain. Classify the first irreversible error on each failed launch offline by unique legal maximizer, tie or unvisited row. No diagnostics flow back into training.

Average paired differences within partitions, then give all 36 partitions equal weight. Use the same 48,000 resamples of complete partitions for all tests, drawing 36 indices each with Random(24121042).choices. Use exact rational signs, including ties. The two-sided percentile intervals use zero-based sorted indices 100 and 47,900 for a 12-test Bonferroni level of 99.5833%, and 1,200 and 46,800 for descriptive 95%. A gain requires a strictly positive adjusted lower bound and at least 27 positive partitions. Reverse for loss. Otherwise leave the direction unresolved. Never pool with previous panels.

Report training and teacher time, exposure, B5, worst bucket, peak-to-end decline, three consecutive 80% checkpoints with nonattainers retained, shift, burn errors where coasting was feasible, individual launch wins and losses, and the previously difficult height 15, velocity −4, fuel 8 wherever present. Check sensitivity at the last checkpoint before any peer needs a recycled draw, to omitting a partition and to removing a single initial condition. These checks are descriptive and never change a decision.

## Storage and recovery

Four-digit run numbers from 1000 form an independent series. Earlier three-digit studies retain their own immutable budgets and source files. Limit all new raw records to 65,000,000 bytes, below the remaining whole-repository allowance relative to 013. Keep the original stop, single-thread, memory and wall-time checks. An interrupted raw write without a receipt must regenerate identical scientific bytes. Retain the original raw file and never rewrite an existing sealed result.
