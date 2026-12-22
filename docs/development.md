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
