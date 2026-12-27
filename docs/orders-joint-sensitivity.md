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

## Observed sensitivity to split composition

In all 64,000 shared resamples the six teacher gaps on 089 were strictly positive. Only 36,440 rows (56.9375%) had 27 or more winning entries **in every column**. These answer different questions. The observed 36 splits pass both registered requirements. Their empirical resamples show that the count is sensitive to which partitions occur repeatedly. No new cutoff is applied to this fraction.

The six observed strict-win masks, including four partial-win patterns, give 749,398 multiplicity allocations. [Integer counting and independent recurrence](../tools/orders_win_counts.py) agreed on all 361 attainable combinations of the minimum and intersection counts. The recurrence tracks the vector of wins from partial masks alone after t draws, then interleaves the remaining all-win and no-win rows in all possible ways. Each method reproduces the exact binomial law of every column and of the intersection.

| Event within one empirical resample of 36 | Shared resamples out of 64,000 | Exact fraction of ordered draws, rounded |
|---|---:|---:|
| All columns have at least 27 wins | 36,440 | 0.571457632 |
| At least 27 entries win in all columns | 27,869 | 0.437060675 |
| Minimum column count equals 27 | 9,979 | 0.156437702 |
| Minimum count equals intersection count | 25,080 | 0.391917751 |

The exact mean minimum count is 26.865702, rounded. The mean on the registered draws was 26.856781. A resampling row may include the same winning or losing split more than once. These are conditional checks on the original data. In particular 57.15% is **not** the chance of passing a test after independent training.

### Which order is weakest?

The columns below count unique and tied minima for each contrast. Inclusive counts sum to more than 64,000 because a tie contributes to every participating order. For 1127 minus peer, 201 was the only weakest order 20,693 times. In 8,705 further rows the minimum was shared by exactly 201 and 210. The original minimum over the six paired means remains the registered result.

| Order | 1127 minus peer, unique | Including ties | 1104 minus 089, unique | Including ties |
|---|---:|---:|---:|---:|
| 012 | 0 | 6,621 | 0 | 13,093 |
| 021 | 0 | 6,621 | 0 | 13,093 |
| 102 | 12,068 | 13,002 | 50,826 | 50,912 |
| 120 | 14,801 | 15,755 | 0 | 81 |
| 201 | 20,693 | 29,805 | 0 | 0 |
| 210 | 0 | 8,864 | 0 | 0 |

In the map comparison the minimum was negative on 40,980 draws, zero on 28 and positive on 22,992. This variation is consistent with the wide uncertainty in the map gaps.

### Paired movement relative to 012

The table gives ranks 266 and 63,733 on each column of paired **changes**, in percentage points. This descriptive family keeps a zero identity for 012. Both 012 and 021 are identical at the split level in these two endpoint comparisons. The negative movement observed in the primary sample for 201 is compatible with movement of either sign when the split composition varies.

| Order | Teacher movement range | Teacher increased / tied / decreased | Map movement range | Map increased / tied / decreased |
|---|---:|---:|---:|---:|
| 012 | [0, 0] | 0 / 64000 / 0 | [0, 0] | 0 / 64000 / 0 |
| 021 | [0, 0] | 0 / 64000 / 0 | [0, 0] | 0 / 64000 / 0 |
| 102 | [−0.038874, +0.017146] | 9258 / 60 / 54682 | [−0.183723, +0.094744] | 13088 / 5 / 50907 |
| 120 | [−0.039907, +0.018943] | 10405 / 29 / 53566 | [−0.179695, +0.099431] | 14630 / 4 / 49366 |
| 201 | [−0.041824, +0.017640] | 9022 / 57 / 54921 | [−0.114870, +0.241689] | 51170 / 4 / 12826 |
| 210 | [−0.041734, +0.018778] | 10226 / 53 / 53721 | [−0.118658, +0.234831] | 49746 / 3 / 14251 |

At the observed primary minimum, 201, the missing-only term was strictly largest in absolute value 32,634 times. The tie-only term was largest 30,833 times and the interaction 383 times. There were 150 ties for largest magnitude. Including ties, a largest component agreed in nonzero sign with the total on 62,817 rows. The original sample attributes most movement to missing rows, but which term dominates depends on the split mix. In the separate map comparison at 102 the corresponding counts were 53,072, 10,559, 368 and one tied row. A largest component agreed in sign 61,013 times.

Run [the verifier](../tools/orders_joint.py) with `--pilot` on synthetic rows, then `--size` and `--detail`. It reports every tied set of minimizing orders and the exact integer masses. An ordered index hash and both six-column joint digests match the original registration. In the component lines, E denotes missing, T ties and I interaction. A code such as `E-+` records a negative missing term with positive total. The same calculation uses the 012 baseline in that draw for all subtractions.

### A shorter proof of the count

Only four rows have a mixture of strict wins and other signs. In the order 012, 021, 102, 120, 201, 210 their win indicators are

| Partition | Strict wins | Group |
|---|---|---|
| SH07 | 111100 | A |
| SH17 | 110000 | A |
| SH29 | 111000 | A |
| SH32 | 001111 | B |

Let g denote the multiplicity of all-win rows, a the multiplicity drawn from A and b the multiplicity of SH32. Every other occurrence contributes zero wins. The first two columns have g + a wins each. The last two have g + b wins each. The middle two have at least g + b wins each, because SH32 is a win for them too. The minimum count is exactly **g + min(a,b)**. For the original roster these numbers are 26, 3 and 1. This identity concerns signs. The minimum mean must still be evaluated over the six actual paired sums.

Using group sizes 26, 3, 1 and 6, [the reduced count](../tools/orders_count_proof.py) needs just 9,139 allocations. It reproduces all 361 integer masses from the six-column recurrence. For the event of 27 or more wins in each column, the exact numerator is `60795868198843878045325964884266575214246223078534152192` over `36^36`. This gives 0.571457631939 to twelve decimal places. In contrast, a minimum of **zero or less in the mean gap** is a different event. See [the mean-sign calculation](orders-sign-tail.md).

The reduced check also rebuilds the split scores from per-position failure bits and compares them with independent bucket counts. It reproduces the two ordered six-column digests, the paired movement ranges, the minimizing-order frequencies, the four count totals above and the component counts. Run `python tools/orders_count_proof.py --pilot` for a literal 3,125-word example and `python tools/orders_count_proof.py --minutes 10` for the full calculation. The code uses the numbered receipts directly.
