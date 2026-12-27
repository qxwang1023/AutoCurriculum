# Can a joint resample miss a positive mean?

A post hoc precision diagnostic on the **same** 36 SH splits, final live 1127 minus peer comparison with 089 and the six whole-flight priorities. We already saw that the [registered 64,000 samples](orders-joint-sensitivity.md) all have positive means for each of the six rules. The empirical resampling law allows other ordered samples of 36 draws. Individual splits can favor the peer, so an all-negative sample for one order already has a simple witness by repetition. This follow-up asks how much mass is outside the observed all-positive region. It is distinct from the win-count gate and from the bootstrap interval calculation. It cannot change either. No fresh training, additional exchangeability assumption or new inferential test.

## Finite target

Use the unrounded signed split sums obtained from the registered paired launches. Each one of the `36^36` index words has the same mass. For each fixed order record exact counts for a strictly negative mean, an exact tie and a nonpositive mean. For both the strict negative and nonpositive events, bound the joint probability that **some** order has that event using the same index word for all six. Never multiply independent-order probabilities. This empirical law describes resampling the observed roster. It does not estimate the probability that a newly trained teacher loses.

Use at least the maximum marginal mass as a lower bound. As an upper bound sum marginal masses, discarding identical events or those covered by coordinatewise domination. A second upper bound may sum the minimum split score at each draw, which cannot exceed any of the common-order sums on that word. This pointwise minimum is a mathematical bound only. It cannot replace a realized deployment score.

If feasible refine the joint bounds or count them exactly. A useful identity for an intersection is that on any word on which two sums are nonpositive, their sum must also be nonpositive. A simultaneous upper bound on both values follows by summing per-split maxima, giving a lower bound for their intersection. Stronger finite counting may use only exact integer pruning and must retain all relevant zero boundaries. Print the retained states and the precision actually reached. Do not call a bound an exact joint probability. If bounds differ, identify the unresolved mass.

## Checks

Keep all 36 rows and the five-bucket normalization. Recheck the signed gaps from the per-arm counts with a separate computation from the indexed misses. Require a positive denominator, integer support, equality of mass to the full word count, exact expected sums, and agreement with previous exact marginal empirical percentile positions where available. Verify the event boundaries on small fully enumerated fixtures. The fixed bootstrap seed, rank choices, tests and all primary numbers are unchanged.

Use sizing and synthetic correctness checks before the full calculation. Decompose expensive polynomial operations into bounded units with the same lock, timers, memory and stop checks as the other diagnostics. Limit state and work sizes conservatively. Keep diagnostic summaries and source under the product allowance. Do not store intermediate tables in the numbered runs or delete any original to make space.

## Planned refinement after reading the published split scores

The 021 score always equals 012. On each partition 210 scores at least as high as 201. Thus every strict or closed lower-tail event for 210 also occurs for 201. Keep 012, 102, 120 and 201 as the four distinct candidates for that union. A lower bound uses the largest single mass and all subset sums with pairwise intersections deducted using their upper bounds. An upper bound can deduct lower bounds for intersections on the edges of any spanning tree from the sum of marginal masses. Indeed, if a word has m events, at most m − 1 tree edges join two of the occurring events when m is positive. Compute the marginal laws by combining two independent 18-index halves **within** a column. This does not factor any joint probability across orders.

For a tighter count consider first the union for 102, 120 and 201. Classify rows where the first two differ as A, where they agree but the third differs as B, and where all three agree as C. In this table A and B each have seven rows, C has 22. The three-score minimum on every word can be evaluated by combining three shorter words drawn from the individual groups. On A take the lesser total of 102 and 120 and keep the 201 total separately. On B retain the common first-two total and the 201 total. On C all three totals are the same. Thus the test on any given pair of A and B words requires just a one-dimensional cumulative count on C. The split into A, B and C positions carries its usual multinomial weight. Raw split scores and the possible zero boundary must be retained everywhere. A combination may be skipped only if even choosing the most negative available remaining entries cannot achieve the threshold or its full contribution is covered by an explicit remainder bound.

If the three-column count can be completed, the possible addition of 012 cannot exceed its own marginal mass. Otherwise use a proved bound for any omitted part and print its exact weight. This refinement uses the differing rows already visible in the same endpoint scores. It is exploratory and subject to the same pre-sizing, resource checks and small-case comparisons. Only the original six intervals and win counts govern the decision.

## Observed one-order counts

The following are probabilities under uniform sampling of 36 indices with replacement **from the 36 observed SH splits**. Each column is a mean teacher gap compared with zero. Numbers are rounded scientific notation. None of these events was observed in the registered 64,000 ordered rows.

| Priority | Strictly negative | Exactly zero | Nonpositive |
|---|---:|---:|---:|
| 012 | 7.035306958244e−16 | 5.841075558685e−16 | 1.287638251693e−15 |
| 021 | 7.035306958244e−16 | 5.841075558685e−16 | 1.287638251693e−15 |
| 102 | 5.889953233320e−8 | 8.614996108395e−10 | 5.976103194404e−8 |
| 120 | 4.106714163453e−8 | 5.513752360163e−10 | 4.161851687055e−8 |
| 201 | 6.671265168346e−8 | 6.576205609055e−10 | 6.737027224437e−8 |
| 210 | 5.723979698735e−8 | 5.616021887398e−10 | 5.780139917609e−8 |

To obtain the integer numerator without rounding, run [the half-word checker](../tools/orders_sign_tail.py). Its lines for the six priorities print strict, tied and closed masses in that order. The denominator is `106387358923716524807713475752456393740167855629859291136`. The count retains 508 distinct half-word sums for 012 and 021, 21,369 for 102, 22,097 for 120, 22,393 for 201 and 22,390 for 210. It independently checks the published marginal empirical quantiles at 1/240 and 239/240 by evaluating the exact cumulative mass at each endpoint and at the preceding integer. The empirical quantiles and the sampled simultaneous intervals remain separate.

For an illustration of the sign boundary, repeating just SH21 gives 36 negative summands for every priority. Repeating SH27 gives a zero gap for every priority. Removing either word or pooling its outcome with a neighboring integer would fail the exact count. The real question is the mass of **all** words giving each sign.

```powershell
python tools/orders_sign_tail.py --pilot
python tools/orders_sign_tail.py --size
python tools/orders_sign_tail.py --minutes 20
```

## How many whole splits must change?

The average and the win count respond quite differently. With one substitution, SH01 for SH36, the sampled 201 and 210 counts fall to 26. Their average advantages remain +0.126176 and +0.126969 pp. A single common composition with no more than two copies of any split drops **all six** counts below 27 in three substitutions. Replace SH34, SH35 and SH36 by second copies of SH01, SH02 and SH10. The six counts become 26, 26, 26, 25, 24 and 24.

For a **negative mean**, even the most adverse nine substitutions leave all six columns positive. The minimum number of substitutions is the same if an exact tie is allowed.

| Priority | Fewest substitutions | Smallest feasible repetition cap | Substitutions needed at that cap | Fewest substitutions for <27 wins |
|---|---:|---:|---:|---:|
| 012 | 15 | 4 | 21 | 3 |
| 021 | 15 | 4 | 21 | 3 |
| 102 | 10 | 2 | 17 | 3 |
| 120 | 10 | 2 | 18 | 2 |
| 201 | 10 | 2 | 17 | 1 |
| 210 | 10 | 2 | 18 | 1 |

These minima have concrete witnesses. Keep each unlisted split once in the first two examples. The third example lists the entire sample.

- Omit SH06, 12, 15, 19, 22, 24, 25, 34, 35 and 36. Use SH01 eleven times in total. The six mean differences in pp become +0.050000, +0.050000, −0.006888, −0.005316, −0.006364 and −0.005571.
- Omit SH06, 12, 13, 15, 19, 20, 22, 24, 25, 30, 31, 33, 34, 35 and 36. Use SH21 sixteen times. Even 012 is negative at −0.002381 pp. So are all five alternatives. No shorter substitution list can make 012 negative.
- With at most four copies, a common negative example uses four copies each of SH01, 02, 10, 21, 23, 27 and 32 and one each of SH05, 08, 14, 16, 17, 26, 28 and 29. It takes 21 substitutions. The largest of the six mean differences is −0.000794 pp.

The [finite check](../tools/orders_word_witness.py) compared the exchange solution with a bounded integer recurrence on all 1,165 feasible distance and cap pairs per score vector. The 12 columns of totals and counts have nine distinct vectors. The entire table digest is `85b53c91fe44bb2e70cc7a1ff72d41ee1a9d8b1359b63e0e9c93b43af981f026`. The full check took 56.067 seconds with a 0.332-second longest batch and a 32,956,416-byte peak. It refits no interval. These substitutions reweight the original 36 partitions and introduce no new flights.

```powershell
python tools/orders_word_witness.py --pilot
python tools/orders_word_witness.py --detail --minutes 15
```

Small literal checks used 4, 256 and 46,656 ordered words. Including the extra vectors for the pair bounds, the largest actual half-word histogram had fewer than 57,241 keys. The run covered 18 one-dimensional distributions in 57.432 seconds with a 6.147-second maximum job and a 45,465,600-byte peak. The resulting outer bounds on the probability that at least one order is strictly negative are 7.18961 × 10⁻⁸ to 1.29074 × 10⁻⁷. With ties included they are 7.32200 × 10⁻⁸ to 1.30659 × 10⁻⁷. These values round outward.

## A composition witness for the rare signs

After obtaining the one-dimensional empirical probabilities, and while the joint check is running, we added one expository question. In the same finite population of index words, how far from one appearance of each split is the closest nonpositive mean? Also check strict negatives and a failure of the observed positive-count cutoff. No new resampling rows are used for the registered estimates.

For a word of length 36 let k be 36 minus its number of distinct indices. Equivalently it takes k substitutions, after ignoring the order of positions, to obtain that composition from one occurrence of each SH split. A previously represented split may be repeated up to a common bound m. Use every feasible k from 0 through 35 and every m from 1 through 36, including unrestricted repetition at m = 36. This is a worst-case question within the same empirical probability law. A chosen composition is no estimate of the typical outcome. Analyze each of the six fixed rules on 089 with 1127 against peer, with the original integer gaps. Require the **same** composition across both arms and report all six results for any illustrative word. Do not reestimate the simultaneous intervals or the original pass rate.

For a particular order and (k,m), the lowest achievable total keeps the 36 − k smallest scores at least once and assigns each extra occurrence to the cheapest still-eligible score, through multiplicity m. This follows by exchanging one included high value for an omitted lower value, then exchanging individual duplicates. Break numerical ties by ascending split index to give a reproducible witness. Check the complete table against an independent bounded multiplicity recursion on integers, and check both against literal enumeration on small fixtures. Report the shortest unrestricted distances to strict negative and nonpositive averages, the smallest maximum multiplicity permitting each event, and the same quantities for falling below 27 positive entries. If a witness also changes all six means, compare it to the necessary lower bound from the hardest individual column. Otherwise make no claim of joint optimality. All non-displayed cells remain reproducible from the inputs.

## Joint sign bounds after conditioning

At least one common rule has a strictly negative sample mean with probability about **9.23656 × 10⁻⁸** under the finite SH resampling law. Counting a tie as well gives about **9.33707 × 10⁻⁸**. In 64,000 rows the expected number with a negative minimum is less than 0.006 under that law. Seeing none in the original draws is entirely consistent with these bounds. One row can have a positive mean under every priority while failing the 27-win condition. These results describe resampling the same 36 partitions and say nothing about fresh training.

| Event for at least one of the six columns | Lower bound | Upper bound | Unresolved probability, at most |
|---|---:|---:|---:|
| Negative | 9.2365644276 × 10⁻⁸ | 9.2365644981 × 10⁻⁸ | 7.036 × 10⁻¹⁶ |
| Nonpositive | 9.3370747687 × 10⁻⁸ | 9.3370748976 × 10⁻⁸ | 1.288 × 10⁻¹⁵ |

Bounds here are rounded outward. The exact lower-bound numerators over `36^36`, obtained for the union over 102, 120 and 201, are

- `9826536949861772243772814272432397235820552535654` for negative.
- `9933467247202599906281061038801282736663208627536` for nonpositive.

For the upper bounds add at most `74846772650524956159298572250065663818261` and `136988432846757206969930000616847413704213` respectively. These are the exact 012 marginal numerators. Only the additional words on which 012 is adverse and the three already-counted columns are not adverse remain unresolved. Thus the three-column counts are exact, the full six-column count is bracketed. The difference between the two events also bounds the probability that the minimum is exactly zero. A zero minimum requires that **no** column be negative.

### Implementation and cross-checks

[The conditional reader](../tools/orders_sign_joint.py) uses a common score unit of 676,133 raw integer units. Write the A totals as (p, q) after minimizing over 102 and 120 on A alone, the B totals as (r, s), and the common C total as t. The score used for the event is `min(p+r,q+s) + t`. The condition `p-q + r-s <= 0` selects the first contribution. The strict complementary test selects the second, counting exact equality only once. A direct sum reads the C histogram and cumulative counts. A second method sorts the differences and maintains a cumulative distribution of the eligible second-group scores plus C using a Fenwick tree. It counts the equality atom separately. An initial A or B subtotal is discarded only when it is already impossible to reach zero with the best remaining scores.

The first sizing check stopped at a self-imposed limit of 1,450,000 stored pairs before reporting an estimate. The final implementation retained that limit. It removed obsolete A lengths and streamed B in pieces of at most 32,000 score pairs. Re-sizing took 148.707 seconds, with a 1.935-second maximum batch. The largest retained raw A layer had 113,358 keys, and 1,063,990 A pairs were needed across lengths. The B scan passed 2,301,214 entries through 95 pieces. The full calculation used 71,548,337 inner updates and took 706.933 seconds, with a longest batch of 3.390 seconds and peak process memory of 278,511,616 bytes.

All 111 still-feasible ranges for A's 201 score and B's two scores matched their own unpruned one-dimensional recurrence. Each check includes the zero boundary. The direct and sorted methods agreed on 45 overlapping length pieces and on every piece of a small 46,656-word fixture. The fixture was also exhaustively enumerated in its original order. Further tests check ties, all-positive groups, repeated letters and different streaming limits. The residual bound above is retained in full.

```powershell
python tools/orders_sign_joint.py --pilot
python tools/orders_sign_joint.py --size
python tools/orders_sign_joint.py --count --minutes 65
```
