# Development on independent partitions

[Registration](multisplit-protocol.md) · [Original development study](development.md)

The design stage uses D01–D04 exclusively. Each D partition has its own training, development and sealed lists. Only the training and development files are opened for these measurements. The outcomes below use six paired training seeds per partition. They do not estimate confirmatory uncertainty.

## Pilot and recovery

[Run 014](../runs/014/recovery.json) uses two additional seeds on D01 and a 4,000-step budget. The process exited with code 73 after writing the second classroom record but before its receipt. A fresh process retained the first batch and computed the other nine. All ten binary records matched uninterrupted execution byte for byte. The benchmark tests compare the five baseline learning histories against version 007 using identical task lists, actions, tables and decisions.

The storage format records five ternary actions per byte and each completed or censored lesson's launch index. Confirmation snapshots store exact binary64 replacements, allocation times and bit masks. Each decoded table is checked against a digest. Design and validation keep training records, decisions, every snapshot digest and development score vectors.

## Paired baselines

[Run 015](../runs/015/development.json) used 40,000 interactions per student and 21 checkpoints. The first row is the reference for the encoder comparison. The second is the reference for teacher selection. Area is the normalized integral of equal-bucket success. End and B5 are the final development scores.

|Fuel encoder|Teacher|Area|End|B5|
|---|---|---:|---:|---:|
|Original|Uniform buckets|0.85840|96.25%|86.19%|
|Partial|Uniform buckets|0.93288|98.17%|90.95%|
|Partial|Fixed|0.82502|97.41%|87.38%|
|Partial|Rolling|0.80220|97.56%|87.98%|
|Partial|Progress|0.93031|98.48%|92.38%|

[Error counts and exposure](../runs/015/diagnostics.json) locate 76 of the 77 partial-uniform endpoint failures in B5. Every failed start had an allocated encoded Q row during training. Over the first 8,000 steps, exploratory training success was 29.3% on B1 and 10.8% on B5. Over the last 8,000 these rates were 84.9% and 67.2%. Progress allocated 19.5% of starts to B5. A persistent gap may give a more useful teaching signal than a short-term change.

## Feedback and the first reversals

The [error teacher](../autocurriculum/multi/policy_balance.py) counts wins in each bucket's own recent history. With `w` wins out of `n` completed flights, estimate success by `p = (w + k/2) / (n + k)`. Give the bucket weight `prior × exp(g × (0.5 − p))`, normalize the five weights and mix in a fraction of uniform draws. Ignoring outcomes fixes the sampling probabilities at their prior values after mixing. Evidence is captured *before* the selected student flight. An unfinished last flight contributes interactions but no outcome.

- [016](../configs/design/016.json) started with a common prior, 64 recent flights, 16 pseudo-observations, gain 4 and 25% uniform mixing. [017](../configs/design/017.json) doubled the gain to 8. Both endpoints improved on D. [018](../configs/design/018.json) raised it to 12. B5's share increased from 32.9% to 39.3% but area and end success fell slightly.
- [019](../configs/design/019.json) set a fixed prior so the control approximated 017's average allocation after mixing. This diagnostic comparison changes the prior relative to 017. Its control is directly matched to 019. The feedback-free control gained 0.00675 area and 0.87 percentage points at the endpoint over uniform. The 017 difference from this control was only +0.00093 area and +0.29 points. Two of four endpoint differences were negative.
- [020](../configs/design/020.json) doubled 017's history length. At 98.91% its endpoint was below 017's 99.33%. [021](../configs/design/021.json) tested how much independent within-bucket permutations could help. Each bucket used a reproducible, separate stream. Coverage raised the feedback-free endpoint to 98.51% but the adaptive recipe fell to 98.83%. In the compact training record a rule suffix `_revisit` denotes any teacher-selected index, including the first draw in a permutation.
- All 28 of [017's remaining development misses](../runs/017/diagnostics.json) were in B5. [022](../configs/design/022.json) reserved some draws for previously failed tasks in the same bucket. The control uses exposure counts, ignoring outcomes. Both arms pay for every retry with real training interactions.

These are paired **development** observations. The same 24 seeds are reused in design so the best values are susceptible to selection bias. The independent V and S partitions have separate purposes.

## Separating the timing and intensity of feedback

In 022 the mean across-bucket drop from peak to endpoint rose to 0.86 percentage points. The endpoint was 98.69%. Failures during exploration need not signal a persistent gap in the greedy policy. [023](../configs/design/023.json) shortened the recent window to 32. That slightly improved area over 017 but lowered the endpoint.

Over the first 8,000 steps, [024](../configs/design/024.json) increased the prior weight of B5 from 1 to 2. Its launch share went from 27.3% to 41.3% in that interval. B5 area went from 0.8562 to 0.8746. Each of the other four areas fell, reducing macro area. [025](../configs/design/025.json) kept equal priors and increased the error coefficient only after the first 8,000 transitions. Both endpoint and area fell short of 017.

The [clock teacher](../autocurriculum/multi/policy_clock.py) reads the cumulative step count at the start of the flight. [026](../configs/design/026.json) doubles the weight for B5 only when the counter is at least 8,000 and below 24,000. [027](../configs/design/027.json) uses 1.5 in the same interval. It improved area from 0.94067 to 0.94196 while the endpoint fell from 99.32% to 99.19%. Both outranked 017 by the registered joint criterion. All clock controls preserve interval boundaries, prior multipliers and uniform mixing. They set the error coefficient to zero.

Run `python tools/compare_design.py` to rank all completed D candidates and examine the five bucket areas and B5 exposure at 8,000-step intervals. Every hypothesis and parent is in [the design directory](../configs/design/).

## Robustness of the candidate

[028](../configs/design/028.json) continued 027's multiplier of 1.5 through the last 16,000 interactions. A bucket gets a minimum of 5% at every draw. With no feedback the five probabilities are 20% until step 8,000. After that, B5 receives about 25.45% and each of B1 through B4 about 18.64%. The adaptive version applies the same prior, then uses observed errors before mixing with a uniform draw. D area was 0.94184 with feedback and 0.93570 without it. The corresponding endpoints were 99.31% and 98.58%.

[029](../configs/design/029.json) changed 017's rectangular window to geometric age weights with decay 63/65. Its area fell to 0.93785 and its endpoint to 98.83%. [030](../configs/design/030.json) started 028's prior at 4,000 interactions. B5 received 39.4% of draws, but the endpoint fell to 98.98%. Earlier prioritization and a larger share both have costs.

Reducing the uniform component to 10% in [031](../configs/design/031.json) gave 0.94187 area and a 99.13% endpoint. Raising it to 40% in [032](../configs/design/032.json) gave 0.93749 and 98.89%. [033](../configs/design/033.json) halved 028's smoothing count. Its 0.93746 area and 98.77% endpoint put it last by joint merit.

## Shortlist

The [frozen ranking](../runs/040/decision.json) includes every adaptive recipe. The development stage used 744 student runs, including five baselines and eight feedback-free ablations, for 29,760,000 training steps. All 18 adaptive means were positive on both metrics relative to partial uniform. For 022 only three of four splits were positive on each metric. For 025 three were positive for area and four for end success. The three finalists were positive on all four D partitions for both metrics.

|ID|Area gain|End gain in percentage points|Joint merit|
|---|---:|---:|---:|
|028|+0.008956|+1.1348|0.014032|
|027|+0.009077|+1.0157|0.013885|
|031|+0.008986|+0.9605|0.013633|

The small differences among these three development scores are not evidence of a true ordering. Each has a separate feedback-free control with identical clock boundaries, priors and mixing. The [replication guide](multisplit-records.md) describes how the validation score and locked training jobs are generated.

## Independent selection

The [validation pass](../runs/040/development.json) used V01–V04 with 24 fresh paired seeds and the same 40,000-step clock. The uniform reference achieved 0.92262 area and 97.44% end success. The second set of differences below compares each teacher to its own feedback-free control. All gain columns use the indicated direction. None of these 168 students enters confirmation.

|ID|Area gain over uniform|End gain in points|Area gain over control|End gain in points|Selection score|
|---|---:|---:|---:|---:|---:|
|031|+0.014345|+1.4209|+0.008626|+0.8257|0.024467|
|027|+0.011063|+1.1586|+0.006840|+0.5476|0.018865|
|028|+0.010363|+0.7381|+0.006035|−0.0395|0.012071|

The validation ranking reversed the design ranking. In particular, 028 gained area over its control but ended very slightly below it. The [decision](../runs/041/decision.json) freezes 031. All four V partitions showed positive area and endpoint differences between 031 and uniform.

### Selected recipe

[031](../configs/design/031.json) looks at up to 64 completed training flights per bucket, with eight pseudo-wins and eight pseudo-losses. At a flight's first step, let `p = (wins + 8) / (count + 16)`. Each weight is `prior × exp(8 × (0.5 − p))`. Priors are 1 except for B5, which has prior 1.5 starting at step 8,000. The final probability is `0.02 + 0.90 × weight / sum(weights)`. The initial probabilities are 20% each.

The control holds the error multiplier at one. From step 8,000 the control samples B5 with probability 26.55% and each of the other buckets with probability 18.36%. A comparison with this control isolates the effect of turning on feedback under this prior. It cannot distinguish the timing of individual reactions from the change in aggregate task frequencies caused by feedback.

The [preflight record](../runs/041/preflight.json) binds the training, audit, endpoint, reporting arithmetic and inference code before any S student is created.
