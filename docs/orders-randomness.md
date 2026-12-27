# Why can fresh choices differ from a whole-flight order?

This is a **post hoc diagnostic** of the existing exact probabilities. It was prompted by the differences at 118 arm, student and start combinations in SH. The [primary protocol](orders-protocol.md) and all sealed counts, samples, orders and estimates are unchanged. Nothing in the calculation changes a flight or updates a policy. Use the final frame, five SH arms on all 355 launches, and two SC arms on the two original stress launches. SC probabilities in this diagnostic are for individual launches. The registered calculation of the two-launch product remains separate.

## A trajectory identity

Let V(s,L) be the exact probability of landing with fresh independent uniform choices, given the full state and L remaining steps. At a terminal node V is the observed binary outcome. For one fixed order replayed from the original launch, sum the following difference over its actual steps.

`V(current, L) − V(next, L−1)`

Intermediate terms cancel. The sum is V at launch minus the actual landing indicator. Averaging over the six fixed orders gives the exact difference between the two types of randomization. A single available action contributes zero. At the first decision with multiple available choices, every order has reached the same state. Exactly 6/k orders select each of k eligible actions. The six contributions at that first decision therefore sum to zero. At later decisions, the orders reaching a state need no longer select equally often among the eligible actions. The earlier choices and their continuations matter.

Keep exact arithmetic with denominator `6 × 6²⁴` per launch and a factor for macro weights when combining SH. Group contributions by the type of the first decision with more than one eligible action and the type of the current decision. The first position in each label is the first type. `EE` and `ET` start at missing rows, `TE` and `TT` at tied rows. The second position is the current type. All four terms sum to one difference. A tie always has a stored mask. An absent row at zero fuel has one eligible action and contributes zero.

## Coverage and independent calculation

Any nontrivial first choice admits a different first action under some common order. Thus the endpoint event index includes every student and launch that can have nonzero probability differences. Positions outside the index have identical actions under all orders, and every fresh path there also coincides. Keep them in every denominator and prove completeness by matching the number of flexible flights and the sealed per-arm probability counts, deterministic outcomes and aggregate probabilities. Include every indexed launch in the derived table even when its gap is zero.

As a separate numerical check, read the frozen policies with the alternate reader. Follow a tree of prefixes, retaining exactly the orders consistent with each prefix. At a node reached by m orders, let m(a) be the count choosing a. The contribution is the sum over eligible actions of `(m/k − m(a)) × V(child)/6`. Propagate absolute counts to children. Use exact rational values in this calculation. Compare all four contributions and the per-launch identity to the table. Use only another read of the original student and the recorded common orders. A mismatch invalidates this diagnostic until resolved and never changes a primary row. The local limits, lock, pilot roster and stop rules still apply.

## Observed differences at step 40,000

The direct prefix-tree check visited all 1,278,384 arm-specific positions. Of these, 2,995 had multiple eligible choices somewhere on the original path. Fresh and whole-order probabilities agreed exactly on 2,877 of these positions. All 118 discrepancies appeared in 11 SH partitions. They changed probabilities within a set of outcomes already seen among the six whole orders. Across the full endpoint population there was no position with a fractional fresh probability and six identical success bits. The initial empty table in SC illustrates why this last observation cannot be assumed at other checkpoints.

| Panel and arm | Flexible positions | Fresh higher | Fresh lower | Equal | 012 failures among flexible positions |
|---|---:|---:|---:|---:|---:|
| SH 1127 with 089 | 515 | 31 | 0 | 484 | 22 |
| SH peer | 635 | 29 | 3 | 603 | 157 |
| SH fixed | 729 | 30 | 1 | 698 | 289 |
| SH 1023 | 626 | 19 | 5 | 602 | 143 |
| SH 1127 with 1104 | 376 | 0 | 0 | 376 | 9 |
| SC 1127 with 089 | 19 | 0 | 0 | 19 | 19 |
| SC 1127 with 1104 | 95 | 0 | 0 | 95 | 1 |

The 640 flexible 012 failures all had fresh landing probability **exactly zero**. A non-flexible path cannot change its outcome. Every finite sequence of eligible choices has strictly positive probability under fresh uniform choices, since the horizon is 24 and each choice has probability at least 1/3. Thus no permitted tie or missing-row decision could rescue any 012 failure in the specified terminal panel. This concerns eligibility under the frozen policy. A physically possible landing can require a thrust outside the set of maximizers.

In the SH primary comparison, contributions to fresh minus whole-order advantage in pp are +0.000349406 (EE), −0.000435926 (ET), +0.000206316 (TE) and +0.000484177 (TT). The net change is about +0.000604. The same signs do not apply to each student. See the [SH01 example](../report/orders.html?lang=en#split=SH01&arm=clock&seed=5522669967&b=4&i=4&frame=20&scope=both&order=102) where the probability rises from 1/3 to 1/2 and the [SH04 example](../report/orders.html?lang=en#split=SH04&arm=prior&seed=5957486710&b=5&i=17&frame=20&scope=both&order=102) where it falls from 1/3 to 1/9. These are separate explanatory examples from the fixed and 1023 comparison arms.
