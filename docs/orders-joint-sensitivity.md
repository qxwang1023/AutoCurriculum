# How often do the same partitions make a particular order the weakest?

This is a **post hoc diagnostic** on the existing 36 SH partitions. It follows the registered result that each of the six columns passes the gate, with 27 wins for 201 and 210 and only 26 partitions winning in all six columns. We also saw a sign change in the map comparison. No estimates, thresholds, intervals, order choices, stopping rules or samples are replaced. No SC data enter. These are sensitivity summaries of the observed splits, with no new evidence from training.

## Shared resampling rows

Use precisely the existing 64,000 ordered samples of size 36 from the registered seed. Keep the same index in every column and every arm, matching the sealed index and joint order digests before reporting anything. Use the enrolled students and five buckets on 089 at step 40,000 for 1127 minus peer. The secondary 1127 map comparison 1104 minus 089 stays separate. The following questions concern the joint intervention, with the original six orders throughout.

1. Which orders attain the minimum paired gap in each resampling row? Report exact tied sets, including all ties. Distinguish a single weakest rule from inclusion among possibly many weakest rules. Distinguish a change of the minimizing order from any negative overall gap. Keep both sign patterns and ties in the totals.
2. How much does each order move the gap relative to 012 **in the same row**? Show the two empirical quantiles at the original zero-based ranks 266 and 63,733 for those paired changes. This is a separate descriptive family of six movements, including the zero identity. Analyze the sign of each change. Do not subtract marginal interval endpoints, relabel a gap interval as a change interval or use the ordinary percentile interval on the selected minimum.
3. At the previously observed minimum in each comparison, use those same index rows to compare the empty-only change, tie-only change, their interaction and the total change. In each draw recover the joint change exactly. Ask which of the three components is largest in absolute magnitude and whether that component has the sign of the total. Count all ties explicitly. This reports the sensitivity of a description selected using these same data. It supplies no new test of mechanism or causal ranking.

## What happens to the count of winning splits?

For the **primary** contrast also count the number of strictly positive entries in each resampled column, with multiplicity. Examine the distribution of the smallest of these six counts. Check the original count cutoff at 27 without tuning it. The number of wins common to all six columns cannot exceed the minimum of the column counts. Keep their difference and all equality cases. Do not turn this into a new success probability for the original decision. There is no nested interval calculation.

An independent check uses integer counting, without drawing samples. Encode one six-bit mask of strict wins per original partition. Group equal masks and condition on the multiplicities of the distinct masks in 36 draws. An allocation with multiplicities `n[i]` and group sizes `m[i]` represents

`36! / product(n[i]!) × product(m[i] ** n[i])`

ordered draws, out of `36 ** 36` in total. Verify each column's complete win-count distribution against its binomial law and the common-win distribution against the row intersection. Retain all tied and negative entries as non-wins in this count only. Check the joint minimum and common count using a second recursion, with the original mask counts as integer coefficients. Include simple fixtures where moving between rules shifts the winner and where all rules agree. Bound the number of states before a full scan. No new raw records.

This distribution is conditional on empirical resampling of these 36 units. Repeated partitions supply repeated entries in a bootstrap row. They do not represent new independent training. The percentile analysis in [the registration](orders-protocol.md) and the original observed positive-split counts remain the only primary decision.
