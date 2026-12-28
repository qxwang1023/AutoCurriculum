# When does one order reproduce the intersection?

[Primary plan](retention-protocol.md) · [Earlier supplementary checks](retention-checks.md) · [Binary evidence](retention-format.md)

This is a post hoc diagnostic prompted by the first summary of 1149. The 40,000-step SH gap agrees with 210 to the displayed precision. The smallest *difference* in the six individual orders was 201. The two intersection rates also agree with the respective marginal minima at that precision. None of those observations alone proves that the same positions pass. This check uses the same observations again. It cannot change the primary result or justify selecting an order in a new task.

## Exact set check

Keep the six bits in the same order as 031. For one person, start and checkpoint let M be the set of successful priorities. For sustained coverage let M instead be the intersection of those sets from that checkpoint through the last. Recursively intersect the last set with each preceding one. For every set verify that all six bits are present exactly when the corresponding J or S indicator is one. Within SH compare all six J marginals to the old counts and the aggregate J and S series to the signed 1149 reductions. Check SC independently by fuel map and height, without including these flights in any SH calculation.

For each nonempty subset C of the six orders, an extra success is a position where C is contained in M but M lacks at least one bit. There are no missed successes by construction. Count extras, keeping both their unweighted frequencies and their original positive weights. A subset reproduces the full result on an observed panel if and only if it has no extras. This is stronger than equality of two signed gaps. To check an entire panel use a union of observed incomplete patterns across the specified arms and frames. To check the endpoint, consider the last frame alone.

Publish counts of extras for each individual order, every smallest subset that recovers all positions, and the first observed address of a 210 exception when present. Use the original split, student, bucket and start order to break ties at a given frame. Separate J from S, ordinary from challenge, and a single arm from a common restriction across arms. For the two single-scope interventions also inspect the two registered SH mechanism frames for live and peer. Preserve the six-order comparison even where a smaller set happens to work.

Example with two launches and three orders. Suppose the success sets are {1, 2} and {2, 3}. No launch succeeds under all three. Using only order 2 produces two extra successes. Either other order by itself produces one. Only the pair {1, 3} among the three possible pairs reproduces the intersection. A tie in two arms' extra counts can make a gap match while each arm's shortcut remains wrong.

## Fragility of the support rule

The registered win count sits on its boundary. Show the effect of omitting each whole split on the mean, with sign counts on the remaining 35. Do not test the 36-split threshold on a 35-split panel. For a fixed 36-draw empirical resampling law compute the exact chance of reaching 27 positive split draws from the observed positive fraction. It describes repeated sampling of these particular signs and is neither a p-value nor a confidence level. Compare the percentile ranks from the registered 64,000 replicates with deterministic bounds for the corresponding quantiles of the empirical split-mean distribution, or with an exact calculation if tractable. Disclose the resolution of any bounds. No adjustment to the registered draws, percentile ranks, decision or teacher is allowed.
