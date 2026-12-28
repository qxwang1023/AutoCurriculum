# How much can a sparser checkpoint grid hide?

This is an exploratory sensitivity check added after the first study summary. The original 21-checkpoint result and the count of students' launches with losses are known. No new training observation is available. Use two prespecified coarser grids while deriving the detailed report, retaining both endpoints.

|Training steps between observations|Original frame indices|
|---|---|
|4,000|0, 2, 4, …, 20|
|10,000|0, 5, 10, 15, 20|

At each retained checkpoint J is unchanged. For each enrolled position recompute the sustained indicator by requiring J only at the retained checkpoints from there through the end. The coarse indicator must be at least the original S evaluated at the same frame. Equality is mandatory at the final frame. Count the positions whose apparent sustained coverage is inflated at least once. Keep the full denominators, including terminal failures. Record the first such position in enrollment order with the first skipped failure it hides when one exists.

For a given arm measure three areas using the original normalization over 40,000 training steps.

1. A integrates the original S on all 21 frames.
2. B integrates that same S using only the retained frames as vertices.
3. C integrates the newly computed coarser sustained indicator on those vertices.

Then C − A = (C − B) + (B − A). The first term is the effect of failing to see losses on the omitted frames. Its sign must be nonnegative within each arm. The second is the numerical effect of changing trapezoid widths on the original curve. It can have either sign. Neither term is constrained to be positive in a contrast. Report live, peer and clock separately and keep the original live-minus-peer comparison primary.

For example, one launch with J = `10111` has full S = `00111`. Looking only at indices 0, 2 and 4 gives apparent sustained coverage `111`, although frame 1 failed. The corresponding A, B and C are 5/8, 3/4 and 1. A persistent failure at the last checkpoint instead forces all three sustained areas to zero.

The exercise reveals missed losses *on the observed grid*. It cannot bound the rate of hidden losses between actual observations without additional information about training.
