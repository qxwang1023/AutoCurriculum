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
