# What if the six orders are assigned with unequal probabilities?

This is a post hoc question about the **same SH endpoint and shared whole-panel rules**. The registered six results are already known. Two orders have exactly 27 positive partitions in the primary contrast, yet only 26 partitions win in every column. The map comparison changes sign. Those observations motivate this diagnostic. There is no change in the main gate, training, weights, enrollment or resampling.

Use both interventions at 40,000 steps. Keep the primary comparison on 089 and report the other three original SH contrasts separately. The probability vector p has six nonnegative entries in 012, 021, 102, 120, 201, 210 order and sums to one. In each deployment draw **one** common order and apply it to everyone and every decision. Keep p common to all partitions. Do not let the two teachers draw independently. Do not choose an order separately for each partition.

For each partition i and order o let D(i,o) be the paired difference with its original five-bucket weights. The **expected** difference in that partition is the dot product of its row with p. Take the mean over the same 36 partitions. The mean and a simultaneous lower confidence limit are linear combinations of the six point estimates and the six simultaneous lower limits respectively. This uses only their joint coverage event. The smallest value of either combination is attained at a pure order. Any bootstrap limitations carry over. The lower limit uses only the appropriate contrast's family.

There are two different win counts. The expectation of the number of positive partitions in one actual deployment is the weighted average of the six integer win counts. The number of **positive expected partition differences** counts the strict signs of 36 dot products. Ties do not count as positive. This latter diagnostic can depend on how the winning partitions overlap. The registered decision uses the six actual columns.

## Checks before examining the new mixture results

1. From 012 to each other order vary the probability of switching the entire deployment from zero to one. Keep all exact roots of the 36 row differences and the overall mean in the closed interval, including endpoint ties. Count wins, ties and losses at each root and between successive roots. Verify the aggregate break-even value against the existing endpoint result where defined. Record which partitions change sign or draw. If two rules tie on a partition for every probability, keep that zero.
2. On the entire five-dimensional simplex of six probabilities find the smallest possible number of strictly positive expected partition differences. For every face with s positive weights, enumerate intersections of s−1 independent zero rows with the normalization equation. Include all pure orders. Use rational weights and integer row sums. The minimum over this finite list is exact. At any given p, require every nonpositive row at p to stay nonpositive. The closed feasible polytope is nonempty and bounded, hence contains a vertex. Such a vertex cannot have more positive rows. A row that does not contain both signs within the support is either strictly one-sided or constant zero there and supplies no independent equality.
3. Find the largest count as well. Rows that are nonnegative and sometimes positive can all be won with strictly positive weights. A small rational move from any witness toward uniform weights preserves strictly positive rows and achieves this. For rows with both signs, any nonempty set of simultaneous strict winners admits a positive common margin. At a vertex maximizing the smallest margin among those winners, s independent active rows on a support of size s tie at that margin. Enumerate such intersections and evaluate the resulting signs. Always include uniform weights. This gives the maximum, with no grid search or tolerance.
4. Check independent certificates for the extremal claims. If some support is too expensive for exact verification under the project guard, identify that scope and leave its bound unconfirmed. For all comparisons keep the original 36 × 6 counts, all zeros, no subdivision of partitions, and the same denominators. Use the sealed landing results, verify scores against the public tables, time small synthetic cases and bound enumeration sizes before a full run. No raw run records are added.

These calculations do not imply a new decision about mixtures, give an interval for the number of winners, or describe fresh step-by-step random choices. The SC stress population plays no part.

## Checking a bound without repeating the intersection search

[The search](../tools/orders_mixtures.py) returns a vector of integer weights for each reported extremum. Divide by the sum to recover the probabilities. [The certificate checker](../tools/orders_mixture_proofs.py) verifies that the vector attains the count, then tries to exclude every better count. It uses only the signed rows and a candidate vector. The two steps below both keep column order fixed.

- **Minimum.** Set aside the rows that win everywhere and the rows that can never win. Say the proposed minimum needs at least `r` wins from the `m` remaining rows. Fewer would require some set of `m − r + 1` rows to be simultaneously nonpositive. For every set of that size, exhibit a nonnegative integer sum of its rows that is strictly positive in **each** column. The weighted sum then stays positive for any probabilities adding to one. The proposed nonpositive set is impossible.
- **Maximum.** Give every row that is nonnegative throughout and sometimes positive credit for a win. All such rows win together under strictly positive probabilities. Exclude the rows that can never win. If at most `r` of the remaining mixed-sign rows can win together, every set of `r + 1` must fail. For each such set exhibit a nonzero, nonnegative integer combination of its rows that is nonpositive in **each** column. The selected rows cannot all have positive expected differences.

If the required set size exceeds the number of candidates, the count is already bounded by the row classifications. Otherwise the verifier tries unit coefficients first, then solves small integer systems by determinants, reducing the coefficients by their greatest common divisor. It recomputes the six signs from scratch for each certificate. A missing witness or incomplete enumeration stops the check. No floating-point tolerances are used for signs, roots or ties.

## Results and a two-row proof

The simplex has six coordinates and five independent dimensions because the probabilities sum to one. The first version of the plan called it six-dimensional. This wording correction predates the empirical computation. The enumeration, normalization and population have not changed.

| Contrast on SH | Fewest wins | Most wins | A minimizing order | Integer weights attaining the maximum, in the fixed order list | Lower / upper certificates |
|---|---:|---:|---|---|---:|
| 1127 minus peer on 089 | 27 | 30 | 201 | 12, 1, 1, 1, 1, 1 | 1 / 0 |
| 1127 minus fixed on 089 | 27 | 31 | 201 | 2, 1, 1, 1, 1, 1 | 1 / 0 |
| 1127 minus 1023 on 089 | 21 | 26 | 012 | 671, 1, 1, 107, 1, 1 | 120 / 1 |
| 1104 minus 089 under 1127 | 13 | 24 | 012 | 28, 1, 10, 1, 1, 1 | 3,876 / 55 |

These are strict signs of **expected** paired differences in the original 36 splits. A zero in the certificate column means the bound follows from counting rows. The weights are witnesses of attainable counts, with no optimization claim about the size of the mean gap.

For the primary comparison, use the [split table](../report/orders_splits.csv) and express each gap below in units of one net B5 landing out of 20 × 5 × 35. The corresponding numerator in the CSV is 35,835,049 per unit.

| Split | 012 | 021 | 102 | 120 | 201 | 210 |
|---|---:|---:|---:|---:|---:|---:|
| SH29 | 1 | 1 | 1 | 0 | 0 | 0 |
| SH32 | 0 | 0 | 1 | 1 | 3 | 3 |
| Sum | 1 | 1 | 2 | 1 | 3 | 3 |

Besides the 26 splits that win in every order, at least one of SH29 and SH32 must have a positive expected gap under every common mixture. Order 201 attains 27. Six of the 36 splits never have positive differences, which caps the count at 30. For a simple example of 30, assign 012 with probability 7/8 and 201 with probability 1/8. The mean gap is +0.149272 percentage points. The signs of expected split gaps are 30 wins, one tie and five losses. The expected number of wins in one deployment is only 7/8 × 29 + 1/8 × 27 = 28.75, and neither individual order wins 30 splits.

On the entire 012→201 segment the win count is 29 at zero, 30 strictly between zero and 1/4, 29 from 1/4 up to but excluding 53/82, 28 from 53/82 up to but excluding one, and 27 at one. SH17 ties at 1/4, SH07 at 53/82, and SH29 at one. SH27 stays tied. The primary mean stays positive. Under fixed teacher 1127 the **map** mean instead reaches zero at 424/731 on the 012→102 segment and at 848/1321 on the 012→120 segment. These are point estimates.

The local browser and Python checked the same 87 exact breakpoints across all 20 two-order comparisons. Each entry contains the comparison, replacement order, reduced rational probability, three counts and the indices of transitions. The ordered SHA-256 is `7550681373a98d99c175488f4ab81e9738d888bed9cd837c06c52597c38bec52`.
