# Which decision ruled out a soft landing?

This retrospective analysis follows the saved terminal actions at 40,000 steps. It was added after the [primary results](../report/split_effects.csv) were known. Its use of reachability is limited to diagnostics. No decision, score or teacher changed.

In the [error browser](../report/multisplit.html?lang=en&error=s08#failures), select a failure and choose **See this decision in the paired replay**. The two vehicles stop at the recorded first irreversible command. Use the previous step to inspect the state before the mistake. The return link leads back to the same error.

## One launch with little coverage

At height 14, velocity −4 and fuel 8, every unit of fuel is needed. The only viable initial command is 1. Command 0 leads to `9, −5, 8`, from which the vehicle cannot brake in time. On this start 031 and partial uniform both landed once in 40 trials spanning five partitions. All 39 failures per group began with 0. The successful sequence in each group was `1 1 2 2 2`.

For 031, 33 of the 39 misses had an unallocated Q row at launch. The single success, S04 seed 5014002, had a training visit to the same height and speed with fuel 7, sharing the row for fuel 6–8. Its three recorded Q values were 0, approximately 0.04338 and 0. [Launch evidence](../report/split_failure.json) · [Inspect recorded decisions](../report/multisplit.html?lang=en&error=common#failures)

## Does missing coverage explain most misses?

The hypothesis from that example was that a majority of adaptive misses came from no Q row or tied maximizing actions. The census rejects it. Among 386 misses, 140 had either condition at the first irreversible step. The other 246 had a unique highest value on a command that eliminated every safe continuation. A tie is evaluated only over affordable commands.

|Method|Misses|No Q row|Tied best|Unique best|First error on step 1|Viable for another observed fuel|
|---|---:|---:|---:|---:|---:|---:|
|Uniform, original bins|1,002|187|250|565|619|309|
|Uniform, partial|567|77|75|415|291|321|
|Adaptive 031|386|105|35|246|239|181|
|Feedback off|509|91|62|356|274|277|

Each method has 45,440 held-out endpoint flights. These raw counts give more weight to larger buckets. The main estimator uses equal bucket weights. The first three diagnostic columns partition misses. The last two overlap those categories. For 031, 181 failed decisions could have preserved a path with a different amount of fuel previously encountered at the same Q row. This is compatible with interference from fuel pooling. The logs cannot establish that pooling caused those particular failures.

Across all launches, including successful ones, 031 had 197 unvisited Q rows and 55 ties at the initial state. Uniform with partial bins had 164 and 99. Looking only at the most frequent failure would have substantially overstated how often missing coverage occurs.

## One unfavorable partition

[S08](../report/multisplit.html?lang=en&error=s08#failures) was the only split with a negative endpoint difference. At 40,000 interactions, 031 alone landed in 15 cases and partial uniform alone in 19. In B5 the counts were 14 and 19. In B4 they were 1 and 0. The other three buckets had no disagreements. The equal-bucket endpoint change is `100 × (1 / 424 − 5 / 280) / 5`, approximately −0.31 percentage points.

For example, at `6, −3, 5` on seed 9451137, 031 used `2 1 1` while uniform used `1 2 2`. The adaptive student's first choice had Q values close to −0.64762, 0.07480 and 0.21246. Only thrust 1 kept a soft landing possible. The student had already encountered that exact state 144 times in training. A held-out launch can occur as an intermediate state.

## Reproduction

The [CSV](../report/split_misses.csv) contains every miss for the four methods. The partner for 031 is partial uniform. The partner for partial uniform is 031. The original uniform sampler is paired with partial uniform and the feedback-free method with 031. A launch is identified by partition, seed, bucket and zero-based held-out index. Step numbers start at 1. The Q row is measured at the last checkpoint. Visit counts are taken before actual training actions, including the last incomplete flight. Empty Q fields indicate an unallocated row. `viable_tie` includes zero-initialized rows when a tied alternative preserves a safe path.

The [report code](../autocurriculum/multi/failure.py) uses minimum fuel to identify the first recorded action after which no safe path remains. The [separate check](../tools/check_split_misses.py) searches directly over finite fuel and remaining time, counts training visits using cumulative thrust, and verifies the paired trajectory. Run `python tools/verify_multisplit.py` from the repository root.
