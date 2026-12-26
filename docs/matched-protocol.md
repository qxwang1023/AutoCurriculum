# A fixed schedule with the practice profile of 031

This is a separately registered mechanism study, planned after the results of [041](multisplit-protocol.md) were known. It addresses a limitation documented at [selection](multisplit-development.md). Turning off feedback under the same prior changes both the distribution of practice and the student's response to it. This study tests the frozen teacher against a fixed schedule with similar exposure. It does not change the teacher, the original experiments or their decisions.

## Frozen comparison

1. **Adaptive** is [031](../configs/design/031.json), unchanged.
2. **Matched** uses one table of 20 five-bucket probability vectors. Derive it once from the 24 training logs of 031 on D01–D04. For each student count draws in each half-open 2,000-step window by the start time of the lesson. Divide by that student's draw count in the window. Average the 24 resulting proportions with equal weight. Use the corresponding vector for a new lesson throughout each window. No running feedback, no new fitted parameter, no access to any old validation or confirmation outcome. Do not round, smooth, or refit. Fitting reuses 960,000 historical development transitions. Report that one-time cost separately.
3. **Uniform** draws equally from each bucket.

The comparison asks whether current feedback does better than a transferable time profile. A new student gets exactly 40,000 interactions, with no teacher probes. Retain the same six partial fuel bins, world, initialization, exploration clock, rewards, within-bucket sampling streams, greedy tie rule and 21 checkpoints as in 041. Pair student, teacher and per-bucket draw seeds across methods. A truncated last lesson consumes its actual steps and produces no success observation. No candidate selection follows this study.

## Independent assignments

Take 96 distinct integers, in order, via `Random(20261223042).sample(range(11000000,90000000),96)`. The first 16 seed fresh M01–M16 stratified partitions of the same finite grid. The remaining values form consecutive sets of five paired training seeds. This range is disjoint from the prior D, V and S seeds. Partitions may share states. Within each partition the 1,072 training, 355 development and 355 evaluation starts are disjoint. Keep the original higher-start grid as a descriptive check.

Register the assignments, exact recipe, fitted probabilities, method order, inference code and analysis before training. Save complete action histories and lossless checkpoint information. For this supplementary cohort, each snapshot is encoded by its ordered training actions, the frozen update, its step boundary and hash. Decoding applies only the recorded actions, without exploration, a teacher, or new sampling. Check each materialized Q table and the entire learning history against their original digests. Independently audit training RNG streams, draws, updates and checkpoint hashes before locking all 240 jobs. Score the restored snapshots only after locking. Commit each score once. Resume by validating and reusing complete records. Rebuild summaries from saved outcomes.

## Exposure check

For both adaptive and matched, calculate five mean student draw proportions per window on M. Total variation is half the sum of absolute differences in the five values. Average it over the 20 windows. Also compute the absolute gap in B5 share over the entire schedule, averaging each student's overall proportion. Call the match adequate only if mean total variation is at most 0.04 and the B5 gap at most 0.02. Always report both, the actual shares of interactions and all outcomes. If either threshold fails, describe the comparison as a difference between policies with unmatched exposure. Even a good average match allows individual and within-window differences. It cannot isolate a pure timing effect.

## Two endpoints for this study only

For **adaptive minus matched**, test the normalized equal-bucket area over the 21 checkpoints and equal-bucket success at 40,000 steps. The directional hypothesis is that responding to each student's own performance helps both measures beyond the fixed profile. Evaluate both directions symmetrically. Compute unrounded within-seed differences, average the five pairs within a partition, then average partitions equally. Retain every partition and pair. The [configuration](../configs/matched.json) fixes two descriptive contrasts against uniform. Keep these results separate from the four earlier primary tests.

Resample 16 whole partitions 20,000 times via `Random(731042).choices` using one shared index series. Use zero-based order statistics 250 and 19750 for the two-sided 97.5% Bonferroni intervals over the two primary endpoints. Secondary 95% intervals use 500 and 19500. For an endpoint, a stable gain requires a strictly positive adjusted lower limit and at least 12 positive partition means. Reverse the rule for losses. An overall win requires both endpoints. Otherwise no such advantage is established. An inconclusive difference does not establish equivalence. Report area, end, B5, forgetting, worst bucket, time to sustained 80% success, shift and wall costs as in 041.

No interim M results may change the plan. If the run cannot finish within the resource bounds, preserve the registered roster and any completed records. Do not report an incomplete set as a completed study.
