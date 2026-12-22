# Development evidence

These observations use the same 355 fixed development starts throughout. No sealed rollouts enter model selection. The shared split seed is 36209. The pilot is separate from the main comparison.

## Pilot and recovery

[Run 002](../runs/002/config.json) used 4,000 interactions with each of four teachers and paired training seeds 11 and 29. The first batch committed normally. An injected process exit with code 73 left raw data for the second batch without a receipt. A restart reused one batch, produced the other seven and matched all eight raw files and eight probe files byte for byte against an uninterrupted run. The [comparison](../runs/002/recovery.json) includes the hashes. Mean batch duration was 0.114 seconds, the largest was 0.133 seconds. A schedule of 770 lessons for the progress teacher at seed 11 reproduced every action and Q snapshot.

The rolling teacher reached neither B4 nor B5 in this pilot. Mean B5 development success was 1/35 at the end. The short run was too small to conclude that this teacher would be unable to progress.

## Baselines at 40,000 steps

[Run 003](../runs/003/development.json) uses eight paired seeds, 21 checkpoints and identical student settings. The first measurement is an untrained policy. Macro success averages five bucket rates equally. Area integrates that macro curve by trapezoids and divides by the full step budget. Training success includes exploration and depends on the teacher's own sampling distribution.

|Teacher|Training success|Dev area|Dev end|Dev B5 end|First B5 step, mean|
|---|---:|---:|---:|---:|---:|
|Uniform buckets|48.64%|0.8563|96.20%|85.36%|38.4|
|Fixed|46.46%|0.7377|96.25%|83.57%|32002.8|
|Rolling|48.73%|0.6810|93.51%|80.00%|29199.5|
|Progress|48.19%|0.8527|96.20%|84.29%|38.5|

At 2,000 steps the uniform teacher's development rates in B1 through B5 were 26.5%, 29.6%, 35.2%, 46.7% and 28.9%. At 40,000 they were 100%, 99.0%, 98.1%, 98.6% and 85.4%. The slack bands are **task types**. They do not induce a strictly monotone ordering. B5 is the fuel-tight endpoint. The worst bucket is also reported separately.

### Failure and testable repair

Rolling spent 96.1% of the first 20,000 interactions on B1 when attributing whole lessons by their start. It saw no B3–B5 lessons in this interval. Across the run it made 21.6 upward moves and 17.6 downward moves on average. Exploration depresses observed training success even when greedy probe performance is high. A gate at 75% over the last 24 lessons can delay exposure for most of training.

**Prediction before the next run.** Mixing 20% uniform preview into rolling selection should bring the first B5 lesson below step 2,000 on average and raise mean development area by at least 0.05 over rolling. The active bucket still controls the gate. Off-bucket previews train the same Q table and do not count as gate observations. Budgets, students, thresholds, task lists and all eight seeds stay fixed.

The progress teacher's area difference from uniform was −0.0036 with a paired 95% bootstrap interval of [−0.0156, 0.0051]. This development result cannot separate the two. No reward shaping is needed to reach high success.

## Controlled preview

[Run 004](../runs/004/development.json) adds the preview mixture to the rolling gate. All eight paired seeds improved on area. First B5 exposure averaged 191.4 steps. Area rose to 0.7710, up 0.0899 from rolling with a paired interval of [0.0737, 0.1058]. End success rose 1.80 percentage points [0.68, 2.95]. Both development predictions held. The repair still trailed uniform by 0.0853 on area.

Next isolate the gain, loss and uniform review components using the original progress baseline. A separate task-uniform control tests the sampling unit. The candidate versions use the same eight development seeds and 40,000 steps. Results are exploratory until evaluated on a frozen protocol.

## Single-component controls

[Run 005](../runs/005/development.json) changes one score or sampling choice relative to the indicated comparison. Intervals resample the eight paired seed differences 5,000 times with replacement. For example, run `python tools/compare.py 005/positive 003/progress` in the repository root.

|Change|Reference|Area difference|95% interval|
|---|---|---:|---:|
|Positive gain only|Progress|−0.0089|[−0.0199, 0.0032]|
|Middle success score|Positive gain only|+0.0032|[−0.0144, 0.0204]|
|No uniform review|Progress|+0.0046|[−0.0046, 0.0147]|
|Task-uniform draw|Bucket-uniform draw|−0.0182|[−0.0288, −0.0087]|

None of the first three component comparisons resolves an area difference here. Task-uniform sampling raises in-training success by 2.78 percentage points and lowers dev end success by 1.92 points. It allocates about 10% of lessons to B5, half the bucket-uniform share. Training success is a poor substitute for fixed probes.

## Shared failure across teachers

All 32 original students in run 003 failed the development start `[3, 0, 2]` at 40,000 steps. The original state encoder pools fuel 0, 1 and 2, even though each admits different actions. Another possible source of error is sparse updates across seven fuel bins.

**Prediction for a separate representation check.** Replacing the fuel bins by three legal-action sets should improve area by at least 0.03 for the bucket-uniform baseline through stronger sharing. B5 may suffer because two and twenty units of fuel now look alike. All four core teachers get the same change. Compare separately with run 003, retain the original representation for the main teacher comparison, and keep both sets of results.
