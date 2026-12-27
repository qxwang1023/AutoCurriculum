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

## Certified minima

The [optimizer](../tools/orders_coordinates.py) ranks the highest bounds first and updates the incumbent as it searches. The [checker](../tools/orders_certificate.py) starts from the stated witness, calculates rational bounds directly by excluding each candidate in turn and branches first on the lowest-ranked included coordinate. Both account for all subsets. Their results agree for the 78 combinations of order and number of omissions through the first strict negative in each column. There is no tie at a smaller cardinality. All gaps below are in percentage points.

|Common order|Minimum at 10|Minimum at 11|First possible nonpositive|Minimum one step earlier|Minimum at first reversal|
|---|---:|---:|---:|---:|---:|
|012|+0.01538650|+0.01134232|17|+0.00008765|−0.00153985|
|021|+0.01538650|+0.01134232|17|+0.00008765|−0.00153985|
|102|+0.00211707|−0.00203630|11|+0.00211707|−0.00203630|
|120|+0.00316529|−0.00101439|11|+0.00316529|−0.00101439|
|201|+0.00240416|−0.00169661|11|+0.00240416|−0.00169661|
|210|+0.00273507|−0.00147246|11|+0.00273507|−0.00147246|

For example, at 201 and k = 10 the reverse checker counts 86,761,567,768,662,893,249,719,290 subsets. It explicitly evaluates 188 promising subsets. For every other subset the upper bound on the loss cannot exceed that of the witness. Recounting the retained positions gives an exact minimum of 1,751,917 / 728,703,360 percentage points. The proof uses integer signs before rounding. The counts of examined subsets are computational evidence, never additional student observations.

### One common set for all six columns

Here is a witness of size 11 for 201. Each triple is a physical launch, in the order height, velocity, fuel.

```text
(15,-4,8) (16,-2,7) (14,-3,7) (16,-3,8) (10,1,5) (15,-2,7)
(13,1,6)  (14,-4,8) (11,1,5)  (9,1,5)    (15,1,6)
```

Both implementations returned identical SHA-256 digests for the sorted coordinates of each set together with its six signs. The size-11 catalogue gives `6f693f9aac1948e9f03c59d63d1b8c54a0dd7dbbb7a6009c2caa451e40b3eb30`. The size-17 catalogue gives `2e6857bfd1c8958aa0754978a5096f827113f93b0ccd075abb37f9928d718f6e`. At size 17 the first bound retained 10,389,673 potential final leaves while the second left 280 for exact evaluation. The agreement covers the identity of all 72 solutions as well as their count.

The 11 coordinates occupy 79 of 1,260 bucket-5 positions across 33 partitions. No partition loses more than five of its 35 positions in this set. They erase the lead in four columns simultaneously. To erase all six it suffices to add the following six coordinates.

```text
(12,-2,6) (13,-3,7) (7,1,4) (12,1,5) (14,1,6) (16,0,6)
```

This common 17-set occupies 119 bucket-5 positions across all 36 partitions. The largest loss of positions in one partition is seven. No set of size 16 or less can erase the 012 advantage. This proves the minimal cardinality of a common set erasing all six leads. It does not claim uniqueness of the witnesses.

|Identical omission set|012|021|102|120|201|210|
|---|---:|---:|---:|---:|---:|---:|
|11 coordinates, 79 positions|+0.01134232|+0.01134232|−0.00049309|−0.00037048|−0.00169661|−0.00085486|
|17 coordinates, 119 positions|−0.00153985|−0.00153985|−0.00586064|−0.00562941|−0.00683628|−0.00594022|

These are selected, highly concentrated omissions. Only two of the 11 are the two named pressure coordinates. Removing just those two retains positive mean gaps, though fewer splits win. The primary result keeps all launches.

## Fixed teacher, switching maps

Using the full 1,782-coordinate inventory, exactly three single omissions reverse the negative point estimates for 1104 minus 089 under 102 and 120. The table shows the resulting paired gaps. The other four orders never reverse under a single omission. Zero counts are retained, with no exact ties across these checks.

|Omitted coordinate|Positions removed|102|120|
|---|---:|---:|---:|
|(14, −3, 7)|2|+0.00535076|+0.00959692|
|(16, −2, 7)|5|+0.04101836|+0.04524118|
|(15, −4, 8)|7|+0.08352536|+0.08777152|

Run `python tools/orders_coordinates.py --size` for the refined preflight, `python tools/orders_coordinates.py --certify` for the minima and both proofs, and `python tools/orders_coordinates.py --maps` for the last table. Each printed minimum is followed by the six paired scores on that same witness.

## Follow-up question after finding the minimum sizes

How special are the smallest witnesses? Once the 11 and 17 bounds were known, we chose a further descriptive check. At size 11 count distinct omission sets producing a nonpositive SH mean in **any** column. At size 17 count the sets doing so in **all** columns. Count strict negatives separately from boundaries that require equality. Find the intersection and union of coordinates among the strictly reversing sets in each case, so that a named coordinate in the first witness need not be mistaken for a necessary one. This is a finite count over the original coordinates. No probability model for missing questions is assumed.

Use an unchanged threshold of zero. Visit a set only if its sum of upper bounds reaches the original advantage, retaining equality. At size 11 search each order and deduplicate sets by the first nonpositive order, checking every sign on that same subset. At size 17 it suffices to search 012 because any all-order reversal has to erase the 012 lead. For each active search verify that the visited and excluded branches cover the binomial count. Check the potential evaluation volume before proceeding. If needed, report a certified partial count rather than labeling a sampled subset as exhaustive. This supplementary question cannot change the previously computed minima.

The [direct search](../tools/orders_sets.py) counts admissible final ranks for each prefix. It then applies the last omission to the already reduced buckets and recounts each actual reversal by rebuilding every bucket. The [independent check](../tools/orders_sets_verify.py) starts from the sparse per-student indices. It constrains the remaining domain after every mandatory inclusion. A coordinate is necessary if the best allowed bound without it falls short. A coordinate can be excluded when its bound plus the largest possible remaining contributions falls short. This calculation uses a common floor on the retained mean per bucket over every possible number of remaining choices. It then branches into disjoint include and exclude cases and checks all survivors by exact rational recount. Both procedures produce an ordered signature of the actual coordinates and all six signs.

The size-11 search found **21 distinct sets**. The signs below use the original column order. An isolated loss under 201 or 102 was more frequent than four simultaneous losses. A set with multiple losses is counted once.

|Pattern|Sets|
|---|---:|
|`++++-+`|6|
|`++-+++`|8|
|`++-+--`|3|
|`++----`|4|

All 21 contain (10, 1, 5), (14, −3, 7), (15, −4, 8), (15, −2, 7), (16, −3, 8) and (16, −2, 7). Their union contains 15 distinct coordinates. In particular, (14, −4, 8) appears in 20 of these sets. The other pressure coordinate, (15, −4, 8), is necessary in all 21.

At size 17 there are **72 sets** that reverse all six. In this case every 012 reversal is also an all-order reversal. The intersection contains 12 coordinates and the union 47. There is no tie on the relevant boundary in either search. These counts are over the deliberately examined combinations of starts, without a statistical claim about missingness.

```shell
python tools/orders_sets.py --size
python tools/orders_sets.py --detail
python tools/orders_sets_verify.py
```
