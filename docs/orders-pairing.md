# Do the same student–launch pairs keep the lead?

This is a **post hoc explanation of the frozen SH endpoint**. It follows the six-order means, the complete stepwise expectations, the 118 arm-specific discrepancies and the smallest omission sets. It introduces no new choice rule, intervention, test or threshold. The original sample includes every failure and every zero. SH and SC are kept separate.

## An exact partition before averaging

Take the same student and start in both arms. Let `A, B` be the vectors of their six joint-rule landing bits, ordered 012, 021, 102, 120, 201, 210. Let `p, q` be their exact stepwise landing probabilities. A trajectory is flexible if, somewhere along the initial 012 flight, at least two eligible actions are possible. Otherwise no rule or stepwise choice can leave that path. A missing row with no fuel can only coast.

Assign each paired position to the first applicable category below and retain the original weight. On an SH start in a bucket of size n that weight is `1/(36 × 20 × 5 × n)`. The sum of the six disjoint contributions must recover each of the six reported differences. The fresh-draw contribution uses `p − q` for that same position.

1. **Fixed actions**. Neither flight has a flexible decision.
2. **Fixed outcomes**. There is a flexible decision, but both exact probabilities are 0 or 1.
3. **Only stepwise draws can reveal variation**. At least one exact probability is between 0 and 1, yet each arm has constant landing bits across the six orders.
4. **Only A varies across the orders**.
5. **Only B varies across the orders**.
6. **Both vary across the orders**. Record separately whether the paired difference nevertheless stays constant.

The second category is justified by finite support. All eligible action sequences have strictly positive probability under independent uniform draws. An exact probability of zero rules out a winning sequence under any common priority and an exact one rules out a losing sequence. The converse need not hold. The third category counts exceptions to the converse. Feasibility of a different action under the physical law alone is insufficient.

A second partition uses the six paired differences. Count positions that always favor A, always favor B, always tie, win or tie, lose or tie, or favor opposite arms under different orders. This differs from comparing the five-bucket averages of an individual student. A position receives one category in each partition, so the two partitions must never be added. In particular, every strict reversal on an individual launch needs a change in both arms.

## Independent checks

Use the same four SH contrasts in their original directions. The table calculation reads all indexed departures and the complete sparse misses for each enrolled student. Validate the index against the sealed probability counts and scores, and check original bucket totals for each order. A separate computation reads the archived policy rows, determines flexibility from the legal choice sets, calculates the six actual outcomes, and sends probability mass forward through the reachable policy states. Compare records before forming averages. Check the total number of positions, exact weight, signs, score sums and zero contributions. Use the designated first dyad for timing and the original local caps. No new raw output is required.

```shell
python tools/orders_pairs.py --pilot
python tools/orders_pairs.py --direct --detail --minutes 45
```

## Observed pairs

The [direct reader](../tools/orders_pairs.py) checked all 36 SH splits. For 1127 minus peer on 089 there are 255,600 paired positions. A single position never goes from a win for one arm to a win for the other under the six shared orders. The **student-level** averages do change sign for seven of the 720 students. Their gains and losses occur on different starts. Grouping by the six-order pattern gives the following exact counts.

| 1127 always wins | Peer always wins | Tied under all six | 1127 wins or ties | Peer wins or ties | Both signs |
|---:|---:|---:|---:|---:|---:|
| 229 | 39 | 255,005 | 158 | 169 | 0 |

The next table groups the **same** positions by changes to the individual landings instead. Every gap entry is the contribution in percentage points to the entire panel, retaining the original weight. Printed contributions may differ from the total in the final digit.

| What can vary? | Positions | 012 and 021 | 102 | 120 | 201 | 210 | Fresh |
|---|---:|---:|---:|---:|---:|---:|---:|
| Neither action path | 254,794 | +0.045238 | +0.045238 | +0.045238 | +0.045238 | +0.045238 | +0.045238 |
| Actions only, fixed outcomes | 176 | +0.105556 | +0.105556 | +0.105556 | +0.105556 | +0.105556 | +0.105556 |
| Outcomes vary only with fresh choices | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Only 1127 varies | 152 | +0.000794 | −0.097604 | −0.099985 | −0.116068 | −0.116068 | −0.070844 |
| Only peer varies | 138 | −0.000794 | +0.084906 | +0.087811 | +0.104687 | +0.104687 | +0.063565 |
| Both vary | 340 | 0 | +0.001572 | +0.001303 | −0.000794 | 0 | +0.000290 |
| **Total** | **255,600** | **+0.150794** | **+0.139668** | **+0.139922** | **+0.138619** | **+0.139413** | **+0.143806** |

In 303 of the 340 doubly varying cases the two arms still tie under each of the six global priorities. Holding both paths fixed is more restrictive than holding both outcomes fixed. Conversely a path with a missing row and no remaining fuel cannot diverge. Both original trajectories had only unique maximizers on 254,694 paired positions, compared with 254,794 without an opportunity to depart.

Across the three other contrasts, the two outcomes vary together at 321 positions for 1127 versus fixed, 326 for 1127 versus 1023, and 120 for 1104 versus 089 under 1127. They tie under every priority at 283, 295 and 120 of those respectively. None of those comparisons had a single paired launch that went from a strict win to a strict loss. All four comparisons kept the original 255,600 positions. The [matched stream audit](orders-coupling.md) explains why even a tie under all six common orders need not remain tied with fresh choices.
