# Checking an execution-rule comparison

[Registered question](orders-protocol.md) · [Historical format](support-records.md) · [Original physics](../autocurriculum/world.py)

## Hand checks

These examples use the dynamics alone or hand-built masks. They never enter either historical panel.

At (15, −4, 8) a coast gives (10, −5, 8). Four full burns lead to heights 6, 3, 1 and 0, ending at speed −1. Full search can group all trajectories by their first thrust to check exclusivity. At (14, −4, 8) that same coast leaves height 9 at speed −5. Even with immediate maximum braking the heights become 5, 2 and 0, with impact at speed −2. An attainable safe path from height 14 is `1 1 2 2 2`. The [breadth-first check](../autocurriculum/orders/baseline.py) merges exact states reached at the same depth with the same first move. It is separate from the policy and uses no stored score.

## Independent per-step draws

Consider an entirely unallocated policy starting at (2, 0, 2). The conditional probability of a safe landing depends on the first thrust.

|First thrust|Next state|Conditional landing probability|Reason|
|---:|:---|---:|:---|
|0|1, −1, 2|2/3|Thrusts 1 and 2 can finish safely. Another coast crashes.|
|1|2, 0, 1|1/4|The only safe continuation is a coast followed by thrust 1. Each has probability 1/2.|
|2|3, 1, 0|0|No fuel remains.|

Their average is 11/36. Every fixed priority order fails. A coast-first order keeps coasting, a thrust-one-first order burns again and a thrust-two-first order exhausts the reserve.

In a complete frozen frame let V(s,L) be the landing probability with L ticks remaining. For each eligible action the continuation value is 1 for a safe landing, 0 for any other terminal outcome and V(s′,L−1) otherwise. Average these values over the eligible actions. The code stores the integer 6ᴸ V(s,L). When k choices are tied or available on an empty row, k divides 6. Sum the child integers and multiply by 6/k. A terminal success contributes 6 raised to L−1 before that multiplication. There is no rounding or Monte Carlo error in this computation. The finite data and model limitations remain.

The [forward check](../tools/orders_uniform_verify.py) instead distributes rational probability mass at each depth. It sums the mass of all terminal states to one. Its other input is a [separate policy decoder](../tools/orders_reference.py). For SC, independent random choices in the two launches give a product **within each student**. The alternative whole-order comparison holds the same order across both launches, first computes the paired outcome and only then averages orders.

## Local and subsequent effects

Let x denote the original outcome, y the outcome under a new rule and z the result of changing only the first divergent action and then consulting the original policy afresh. All three are 0 or 1. The identity

`y − x = (z − x) + (y − z)`

separates the one-decision change from what follows under the new rule. It includes cases in which later choices cancel the initial change. A different partition of the same total counts whether the first divergent row is absent or tied. Adding those two descriptions together would count the effect twice. The separate two-factor interaction compares four complete replays under each common order.

## Joint uncertainty

The registered percentile endpoints use the same list of partition indices in every column. The independent check reproduces them by counting each partition's multiplicity. As a numerical diagnostic it can also compute each marginal bootstrap distribution without simulation. If the 36 observed integer split values are x₁ through x₃₆, start with mass 1 at sum zero. In each of 36 passes add a copy of the previous mass function shifted by every xᵢ. The final total mass must be 36³⁶. Invert this discrete CDF at 1/240 and 239/240. This check is limited to tractable integer grids. It does not change the registered Monte Carlo ranks or remove statistical uncertainty.
