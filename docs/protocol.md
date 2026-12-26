# Locked evaluation protocol

This protocol and both JSON configurations precede held-out scoring. The run lock binds the source, method list, ordered seeds, split fingerprints, raw snapshots, this text and metric code. The evidence from [development](development.md) is separate.

## Questions and units

The primary comparison asks whether progress-weighted sampling improves the normalized area under the macro success curve and the end success rate relative to **both** bucket-uniform and fixed curricula. Positive differences favor progress. Do not claim an advantage over both unless both corresponding paired intervals exclude zero in the positive direction. Interpret each endpoint separately. If progress fails to establish an advantage, keep the fixed schedule as the simple staged recommendation and report any evidence for using bucket-uniform sampling when fast learning matters.

Secondary comparisons examine preview relative to rolling, persistent-error weighting relative to progress and uniform, positive gain relative to progress, the middle score relative to positive gain, no uniform review relative to progress, and task-uniform relative to bucket-uniform. All rankings and secondary comparisons are descriptive. There is no family-wide significance claim.

The unit of comparison is a **paired training seed**. Use the 16 seeds in [study.json](../configs/study.json), disjoint from development seeds. All methods receive 40,000 interactions per seed. Summaries give arithmetic means and sample standard deviations over seeds. Paired intervals are percentile intervals from 5,000 resamples of seed differences with replacement. The RNG stream is keyed by 71237 and `paired-bootstrap`. Report the order statistics at zero-based indices 125 and 4875. Never resample individual evaluation episodes as if they were training runs. No seed or failure is excluded. The initial split is held fixed, so the intervals do not quantify uncertainty across task splits.

## Data separation

The original 2,400 combinations give 1,782 solvable starts. B1 to B5 use spare fuel ≥14, 9–13, 5–8, 2–4 and 0–1. There are respectively 536, 445, 356, 267 and 178 starts. Their ordering measures spare fuel. Empirical success need not be monotone. Within each bucket a fixed shuffle with seed 36209 assigns the first fifth rounded down to sealed, the next equal count to development and the rest to training. Training has 1,072 starts. Development and sealed each have 355. The 415 feasible launches at heights 17–20 form a separate initial-height shift using unchanged dynamics. Score that shift only at the last regular checkpoint.

No learned state is shared between teachers. Each paired seed identifies independent streams for the student, teacher, each bucket's task draws and the hard block. Greedy evaluation uses deterministic minimum-thrust tie breaking, consumes no random draws and never mutates the table. Teacher inputs are the clock, fixed settings, bucket sizes and identifiers and completed training outcomes. No probes feed the teacher. Unseen initial conditions can have occurred as intermediate states. This experiment does not test generalization to entirely new trajectories.

## Primary run 009

Use the seven original fuel bins, one shared Q table per student, the same action mask and unshaped terminal rewards. The ten teachers are specified in the configuration. Episode starts determine which lesson is charged to a 2,000-step sampling window. The budget clock counts every environment step including the last incomplete episode. Censored episodes provide real transitions but no win or loss.

1. Score all 21 regular snapshots at steps 0, 2,000, …, 40,000 once from disk, with the same fixed held-out pool. Use one greedy rollout per start. Save bit vectors for all steps and action strings for the endpoint in this single pass.
2. At each checkpoint average the five bucket success fractions equally. The area is the trapezoidal integral divided by 40,000. Also report the final B5 rate and the minimum final bucket rate within each seed.
3. Forgetting is the mean across buckets of each bucket's historical peak minus its current score for each student. Also report the drop from the macro peak. All peaks include the current point.
4. The 80% target requires three successive macro measurements at or above 80%. Record the step confirming the third. Report the attained count and restricted mean steps with unconfirmed cases charged 40,000 steps. Keep their raw attainment times null.
5. Record mean completed episode length, exploratory training success, teacher CPU-side wall time, and additional environment steps. No extra teacher probes are allowed.
6. The failure example is the held-out start with the most end failures pooled over the four core teachers and all seeds, breaking ties by ascending height, speed and fuel.

## Controlled hard block

Run a separate paired condition for all ten teachers. Use the same 40,000 steps. At exactly 20,000 steps censor any unfinished lesson, save a pre-block snapshot, then force 256 B5 launches with replacement. Every method gets the same ordered starts within its seed. The student keeps learning and annealing. Pause updates to the teacher's observational windows. Resume its normal rule and step clock when the block ends. Duration may differ because episode lengths differ. Report that duration. Verify identical Q values at the onset between matching regular and intervention runs.

Score the pre-block snapshot, the immediate post-block snapshot, then every 500 interactions through 6,000 after resumption and at the training endpoint. Compare B1 pre minus post. Recovery is confirmed by two successive scores at least equal to pre, counting post as offset zero. Report restricted mean time with non-recovery charged 6,000 steps, the count confirmed and mean positive loss area through 6,000. If the initial score did not drop, a short confirmation time only shows retention. These estimates describe an intervention and do not replace the regular learning curves.

## Sensitivity run 010

Repeat the four core regular curricula with the identical seeds, physics, student settings, splits and evaluation protocol, changing only fuel pooling to 0, 1, 2, 3–5, 6–8 and ≥9. Compare each teacher to its own original representation using paired differences. Keep this analysis separate even if it produces better results.
