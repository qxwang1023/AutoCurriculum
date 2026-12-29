# How much can a few student pairs change?

[中文](replication-stress.zh-CN.md) · [Plan written after seeing both endpoints](../configs/replication-stress.json) · [Code](../tools/replication_stress.py) · [Small exhaustive tests](../tests/test_replication_stress.py)

**This is a stress test of the reported numbers.** In each panel there are 360 reciprocal pairs. One student's live practice supplies the other student's peer schedule. Removing one member alone would leave the other side of that exchange. Remove whole pairs, including both students and both arms. Keep at least one pair in each split. Allow the omissions to depend on the observed outcomes, a deliberately unfavorable selection.

For example, imagine three pairs whose signed contributions are 6, 1 and −3. Their average is 4/3. Leaving out the 6 changes the average to −1. Leaving out the −3 changes it to 7/2. If other splits were sampled more often in a bootstrap draw, this split would still use only one of these three omission choices each time it appeared.

The exercise was designed after the main estimates and signs were known. The scores at 40,000 steps, all six priorities, weights within each bucket and the 36 split identities stay fixed. The practice gate is evaluated only on the complete registered enrollment. Selectively retained students need not have matched exposure. The modified scores do not describe a new experiment or an alternative route to confirmation.

## Recompute the limits

Run `python -S -B tools/replication_stress.py --receipt check` at the root. It compares a fresh calculation with [the published results](replication-stress.json). It reads verified SH student totals from 032 and the NH endpoint counts from 1150. Both panels are checked separately against a second calculation of their original contrasts. No model training is needed.

A pair's signed score is the sum of its two students' live-minus-peer numerators. For each number of omissions from zero to nine, removing the largest scores minimizes the mean among the remaining pairs. Swapping a retained high score for an omitted lower score can only decrease that mean. Break equal scores by removing the earlier pair first. The program also enumerates all 1,023 nonempty subsets in each split to check each local minimum. The denominator is restored separately inside each split. Every retained split still contributes 1/36.

- **Breadth.** For each winning split, find the cheapest way to turn its original positive difference into a tie or loss. If necessary, take the cheapest of these costs until 26 wins remain. This is the minimum total cost because omissions in one split cannot remove a win in another. Resolve equal costs in original split order.
- **Mean.** Let `m(s,k)` be the minimum after dropping k pairs in split s. Start with total 0 at cost 0. For each new split and each total cost c, take the minimum of `previous[c−k] + m(s,k)` over feasible k. This gives the worst mean at every total cost. The first nonpositive entry is the minimum cost to erase the numerical mean. The curve is nonincreasing, so the minimum at exactly c is also the minimum at most c.
- **At most one pair per split.** The componentwise minimum removes the largest pair in each split. That single plan minimizes the mean, the win count and every ordered bootstrap sum subject to this cap. It can remove up to 36 pairs even when the cheapest way to lose breadth uses far fewer.

## A bound for the lower endpoint

Use the same 64,000 ordered draws as in the [original test](replication-protocol.md). Allow any total cost strictly below the first loss of breadth. For each draw, repeat the minimum calculation with each split's scores multiplied by its occurrence count. Removing a pair is charged once even when its split is drawn repeatedly. A split absent from the draw has zero weight.

Each draw is allowed its own worst selection. For any single common set of omissions, every modified draw sum is at least the corresponding minimum. Sorting preserves this inequality at each rank. The 1,600th smallest minimum therefore bounds the registered lower rank from below for **every** common selection under the stated cap. A strictly positive bound guarantees that part of the numerical rule. A zero or negative bound does not exhibit any selection that actually breaks it. The bound concerns these particular resampling indices.

The JSON uses one denominator for all signed scores, intervals, minima and lower bounds. Multiply each numerator by 100 before dividing to obtain percentage points. `minimum_by_omissions` begins at zero omissions. In `scenarios`, `omit` lists one-based pair numbers by split. Pair 1 contains student positions 1 and 2 in the relevant roster. `signs` gives wins, ties and losses. `simultaneous.cap` is the total number of omissions covered by the lower-bound calculation.
