# Timing the decision loop of 031

Recorded before implementing the optimized policy. This engineering check does not change either registered evaluation. No new student, task probe or held-out score enters the comparison. [Settings](../configs/teacher-cost.json) fix the histories, acceptance limits and number of pairs.

## Why cache a decision

An exploratory profile on the first development history D01 / 1178781 found 7,097 draws and 4,012 immediate repeats of the full decision. The reference plan accounted for 96 of 129 ms with instrumentation enabled. These timings are diagnostic only. Once a bucket contains 64 results, replacing a win by a win or a loss by a loss changes the queue order but leaves the current sufficient statistics unchanged. The optimization must still advance the queue and apply a new time prior even when all counts agree.

## Correctness gate

Replay every 031 training log from D, V, S and M in manifest order. Use the original independent teacher and task random streams. Compare both policies before each lesson, including a final incomplete one. Require exact probabilities, rule, immutable counts, revisit result and bucket choice. Reproduce the recorded within-bucket index. Update the policies only after a completed lesson. Check the recorded decisions at all training snapshots. Stop on any mismatch. This gate reuses actions and outcomes. It does not rescore a held-out condition.

## Measurement gate

Use only the 24 D histories for timing. Initialize a fresh teacher and teacher/revisit streams for every pass. Include planning, probability validation, sampling, revisit, access to the recorded lesson and feedback. Exclude disk reads, classroom rendering, checkpoint verification, student updates and physics. Warm each implementation with one full pass. Run six consecutive pairs per history with three in each order. Alternate the first implementation across histories. Include every timed pass without filtering. Keep wall times in nanoseconds.

Compute each history's relative reduction as one minus the median of its six optimized / reference time ratios. Require a median reduction of at least 10% across the 24 histories and at least 21 positive reductions, as well as the correctness gate. Show medians, quartiles and the range across histories. These are engineering thresholds on one CPU and do not imply a change in learning or end-to-end training speed. Durations can vary across machines and concurrent workloads.
