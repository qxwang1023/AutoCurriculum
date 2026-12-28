# Supplementary checks for the within-start comparison

These descriptive checks refine the [registered diagnostics](retention-protocol.md). They were specified while the old policies were being replayed, after the 031 results were known and before viewing any 1149 estimates. No comparison below changes the registered decision, teacher, fuel grouping, order set, frame schedule or cohort. The different implementations share observations.

## Recover the endpoint without replay

A complete 1148 miss list records a 16-bit failure set at each listed position. The indices of the six joint rules are 0 and 11 through 15. A launch passes all six exactly when none of those six bits is set. Absence from a validated list means no 1148 failures. Count the union of the two arms' failure sets at each position to recover their overlap of successes. Check all ten endpoint columns in SH and all twelve in SC, including the exact paired products. Repeat the empty-only and tie-only check at the last SH frame.

For an independent area calculation, let t be the first frame of durable success, with t from 0 through 20. Give it 40 units if t is 0, 41 − 2t if t is positive and zero if unattained. Sum by differencing successive durable counts and divide by 40. Compare both split vectors and every resampled sum using independent uniforms and multiplicities. Check the sampled endpoint ranks against the empirical distribution when tractable. A discrete law describes only the 36 observed splits.

## How much of the difference is timing?

Use the same launch pairs, always with their original weights. Split the normalized durable-area difference into three contributions. Pairs that both pass at the end can have different first durable frames. Live-only final successes contribute their own areas. Peer-only final successes subtract theirs. Pairs both failing at the end contribute zero. For the common successes report earlier, simultaneous and later onset counts and the full-denominator contribution. Display the two one-arm counts still in the full comparison. This decomposition does not identify a causal subgroup.

Give the distribution of first and durable frames, with a separate unattained category for each. Show how often a loss is followed by a recovery and later failure. Summarize the first downward transition and the final downward transition separately. Downward transitions are changes between saved evaluations. They need not locate a training step at which a change occurred.

## Are the same people and coordinates responsible?

At step 40,000 check the intersection endpoint per student, over all their starts in each split. Give counts of perfect students, student signs, the largest favorable and adverse weighted student and split effects, and concentration of gross favorable and adverse contributions. For each side sum absolute contributions with that sign, then report the largest and the combined top five, breaking ties by enrollment order. List the complete split distribution. Inspect whether the same split or student can have a different ordering under the intersection and all six marginal comparisons.

Compare removing each split with removing one physical coordinate from every enrollment where it occurs. Keep all students in the remaining splits. When a coordinate is removed rescale only the affected bucket in each split. Separate removal from subsampling a few starts and from changing the frequency of entire splits. All are diagnostics. Include (15, 1, 6) regardless of its rank.

## Mechanism and counterexamples

At 6,000 and 40,000 steps cross-tabulate the original 012 outcome, both single-scope intersections and the joint-scope intersection. Single-scope intersections need not determine the joint result. Inspect disagreements conditional on the original landing and show the exact cells in both arms. At 6,000 steps show the six matched margins, the within-start comparison, the durable comparison and the continuing outcomes of the same launch slots. At the endpoint identify helpful and harmful addresses under the selection rule in the registration. Check first divergent actions against the physical paths and the old 012 outcome, and distinguish the first action change in one flight from losing a six-order success between checkpoints.

Use fresh stepping from each launch as a separate validation. Every word in the independent check is ordered by split, student seed in enrollment order, arm (live, peer, clock in SH or live, joint in SC), checkpoint and original launch order. Within each split, prepend the UTF-8 compact JSON array of split, seed and arm to each member's stream, then emit a big-endian unsigned 16-bit success set for each observation. Verify the SHA-256 digest against the split proof. Separately decode the counts and recompute their contents. Never change a registered count on the basis of a diagnostic.
