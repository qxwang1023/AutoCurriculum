# Can a joint resample miss a positive mean?

A post hoc precision diagnostic on the **same** 36 SH splits, final live 1127 minus peer comparison with 089 and the six whole-flight priorities. We already saw that the [registered 64,000 samples](orders-joint-sensitivity.md) all have positive means for each of the six rules. The empirical resampling law allows other ordered samples of 36 draws. Individual splits can favor the peer, so an all-negative sample for one order already has a simple witness by repetition. This follow-up asks how much mass is outside the observed all-positive region. It is distinct from the win-count gate and from the bootstrap interval calculation. It cannot change either. No fresh training, additional exchangeability assumption or new inferential test.

## Finite target

Use the unrounded signed split sums obtained from the registered paired launches. Each one of the `36^36` index words has the same mass. For each fixed order record exact counts for a strictly negative mean, an exact tie and a nonpositive mean. For both the strict negative and nonpositive events, bound the joint probability that **some** order has that event using the same index word for all six. Never multiply independent-order probabilities. This empirical law describes resampling the observed roster. It does not estimate the probability that a newly trained teacher loses.

Use at least the maximum marginal mass as a lower bound. As an upper bound sum marginal masses, discarding identical events or those covered by coordinatewise domination. A second upper bound may sum the minimum split score at each draw, which cannot exceed any of the common-order sums on that word. This pointwise minimum is a mathematical bound only. It cannot replace a realized deployment score.

If feasible refine the joint bounds or count them exactly. A useful identity for an intersection is that on any word on which two sums are nonpositive, their sum must also be nonpositive. A simultaneous upper bound on both values follows by summing per-split maxima, giving a lower bound for their intersection. Stronger finite counting may use only exact integer pruning and must retain all relevant zero boundaries. Print the retained states and the precision actually reached. Do not call a bound an exact joint probability. If bounds differ, identify the unresolved mass.

## Checks

Keep all 36 rows and the five-bucket normalization. Recheck the signed gaps from the per-arm counts with a separate computation from the indexed misses. Require a positive denominator, integer support, equality of mass to the full word count, exact expected sums, and agreement with previous exact marginal empirical percentile positions where available. Verify the event boundaries on small fully enumerated fixtures. The fixed bootstrap seed, rank choices, tests and all primary numbers are unchanged.

Use sizing and synthetic correctness checks before the full calculation. Decompose expensive polynomial operations into bounded units with the same lock, timers, memory and stop checks as the other diagnostics. Limit state and work sizes conservatively. Keep diagnostic summaries and source under the product allowance. Do not store intermediate tables in the numbered runs or delete any original to make space.
