# How many repeated physical starts could erase the lead?

This is a **post hoc stress check of concentration**. It was planned after seeing the original SH estimates, the single-start omission range and the omission of the two named stress coordinates from SH. It does not refit, resample, or delete an observation from any registered result. The six original rule columns, the cohort, checkpoints, physics, recommendation and decision gate stay frozen. A deliberately selected set of influential launches does not describe a new holdout set. Its interval and its chance of occurring in deployment are unknown.

## Question

Use the original SH endpoints on 089 for 1127 versus its peer. Count all landing differences on all 12,780 launch positions for each arm and order. Keep each coordinate eligible for the search, including zero-effect and negative coordinates. A coordinate is the full physical start (height, velocity, fuel). In the sensitivity calculation only, omit every appearance of a chosen coordinate in both arms and for all students simultaneously. Re-average each affected bucket over the remaining starts in that split. Leave the five bucket weights, student weights, split weights, other buckets and order fixed. Buckets must remain nonempty. There is no mixing of orders within a comparison.

For each joint order separately, look for the smallest number of distinct coordinates whose simultaneous omission could bring its paired gap to zero or below. Also distinguish the smallest number for a strictly negative result. Start with one. Report each independently certified worst value up to that point, together with a witness, affected positions and remaining split signs. Any search over orders must show all six scores for the same witness. A different subset chosen separately for each arm is never permissible. For orientation only, recount the single omissions under the fixed teacher with both maps to locate sensitivity of the two previously seen reversals.

## Finite bound and certificate

Let `x(s,b,c)` be the number of extra landings by the live arm across the same 20 students at this position. Let `C` be the sum of these integers within split s and bucket b, of width n. Ignoring the common positive divisor `36 × 20 × 5`, the unperturbed contribution is `C/n`. Omitting m coordinates with total net count X changes it to `(C−X)/(n−m)`. The loss of advantage in this bucket is exactly

`C/n − (C−X)/(n−m) = Σ( x(s,b,c) − C/n ) / (n−m)`

where the sum runs only over omitted coordinates in this bucket. For a target of k omissions, give every positive numerator the smallest possible denominator `n−min(k,n−1)`. Give every negative numerator the largest possible denominator `n−1`. Sum over all appearances of each coordinate to obtain an upper bound on its loss. With a partial set fixed, adding the largest remaining individual upper bounds gives an upper bound on the total achievable loss in that branch. No assumption of independence between repeated starts or between splits is needed.

Sort by decreasing bound and then lexicographically by the three integers. Visit combinations in that order. Recompute the exact loss at leaves and keep the first maximizing witness. Prune a branch only when its upper bound is no larger than the best loss already witnessed. Keep exact integer multiples of a common denominator. Verify the total number of leaves, evaluated plus certified pruned, against the appropriate binomial coefficient. Recompute witnesses by rebuilding buckets with rational arithmetic. Check small cases by ordinary exhaustive enumeration, including equal bounds, shared starts, negative effects and zeros. An independent verifier can certify the upper bound by enumerating only sets whose total upper bounds exceed a stated witness loss, without repeating optimization.

## Feasibility and stopping

Read the original coordinates and sealed outcomes under the existing CPU, lock, memory, wall, batch and stop rules. Estimate branch counts before attempting large enumerations. Process work incrementally. Preserve exact lower and upper bounds if a full optimization would consume the remaining budget. When only a witness and a certified positive bound for every smaller set are needed to settle the minimum, that is sufficient. Label a witness separately from a proven worst gap. Never infer a minimum from a failed heuristic search. Use the same six rules on both arms, the original denominator and all failures at every retained position. There is no new trial, additional training, raw output directory, decision threshold or selection.

## Tightening the computation after the first size estimate

The first conservative estimate at 20:25 +08 bounded all six gaps away from zero for six omissions. It also found a negative witness with eleven omissions under 201. Its initial bound left many unresolved subsets. The following refinement changes only the algorithm. The original size estimate is available with `--size --coarse`.

Write R for the retained mean in one affected bucket. Since `C = X + (n−m)R`, the loss is exactly `Σ(x−R)/n` over omitted starts. For a particular omitted c, let L(c) be the average of the smallest n−k values among the other n−1 starts of this very bucket. At least n−k starts are retained, none of them c. Consequently `R ≥ L(c)` even with negative differences. Sum `(x−L(c))/n` over every appearance of c. These individual bounds give a second valid branch bound. It avoids inflating the largest positive terms by a factor of n/(n−k). No actual subset may choose a different occurrence of a coordinate to omit in each split.
