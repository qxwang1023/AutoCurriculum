# Additional descriptive checks

The [primary protocol](multisplit-protocol.md) and [preflight record](../runs/041/preflight.json) fix all four primary tests. The checks below were specified separately during confirmation training, before scoring the S partitions. They use only saved bits, actions and precomputed quantities. They do not select a teacher, remove a student from the main results or alter a decision threshold.

## Influence of a single partition

For each primary endpoint, form 16 supplementary estimates. Each leaves out one partition and averages the other 15 paired differences with equal weights. Report the smallest and largest of these means, including which partition is omitted in each extreme. Include the original minimum split difference and the lowest individual paired student difference. These are sensitivity summaries, with no additional confidence level attached.

## Same-start changes at 40,000 steps

For each of the two primary comparisons and the feedback ablation, pair the two students at every identical held-out start and count the four possible success combinations within each bucket. Positive changes are counted when only the first student succeeds. Negative changes count when only the reference succeeds. Distinguish these raw counts from the main equal-bucket estimator. Confirm that averaging each bucket's net change divided by its own count gives the primary endpoint difference.

Look up the earlier [single-split failure](../README.md) at height 4, velocity +1, fuel 2. Only count a trial when this triple actually belongs to the S partition's held-out pool. Record the partition names, method-specific success counts and common command sequences. Do not infer scores at this triple in other partitions. Compare the two uniform samplers to isolate representation. If the triple never appears, report that no evaluation was possible.

All 16 partitions stay in the registered comparison. An individual start might be observed in several partitions. Neither the illustrative flight count nor the number of student differences is used as the independent sample size in the bootstrap.
