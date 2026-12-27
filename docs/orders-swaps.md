# Which individual choices distinguish the six priorities?

This is a **post hoc mechanism audit**. We had already seen all six endpoint estimates, the early crossing, the contribution of two named coordinates in SH and the three aggregate intervention contrasts when writing this note. We have not used the adjacency counts or the four-outcome classifications below to choose any test. This audit adds no rule, threshold, seed, student, teacher or environment. The [registered comparison](orders-protocol.md) and [separate early exercise](orders-followup.md) are unchanged.

## A one-swap change

Place the six priorities on a cycle. Every edge swaps adjacent priorities. The orientation is fixed and used even when the change is zero or unfavorable. The third action keeps its place. Table entries describe a possible **first** difference under the joint intervention, on the physical state shared at that tick.

|From|To|Pair exchanged|Can a missing row differ?|Can an existing row differ?|
|---|---|---|---|---|
|012|021|1, 2|never|mask 6|
|021|201|0, 2|at least 2 fuel|mask 5 or 7|
|201|210|0, 1|exactly 1 fuel|mask 3|
|210|120|2, 1|at least 2 fuel|mask 6 or 7|
|120|102|2, 0|never|mask 5|
|102|012|1, 0|at least 1 fuel|mask 3 or 7|

Both swapped actions must be eligible. Any common action before them must be ineligible. Thus the selected actions before and after the swap are determined at the first divergence. For instance, 201 and 210 can distinguish a missing row precisely when fuel is one. Thrust two then cannot be used, and the decision reduces to a choice between zero and one. A row that is absent with no fuel is still absent but cannot change the path.

For all existing SH and SC final flights, record the six success bits and the number of adjacent edges on which an action changes. A closed cycle has an even number of outcome changes. A constant result can hide changes in actions. A nonconstant result can change two, four, or six times. Classify a nonconstant pattern as determined by the top action alone if orders starting with the same digit have identical success bits for this flight. All other nonconstant patterns need some lower-priority information. This classification concerns only these six outcomes. It does not say that the flight consulted just one row.

For each edge count the first divergent evidence, altitude, fuel and time, distinct paths, changed outcomes, and signed gain or loss. Split the contribution by the first divergent row, and independently by whether the original and alternative still have a landing at that state and immediately after their selected action. A change with the same outcome counts as zero. Report weighted paired changes under the original contrasts, in the direction `gap(to) − gap(from)`. Every cycle sums to zero. The order of the edges does not rank them by importance.

## Four outcomes on one launch

Write `B, E, T, J` for the four landing indicators on a fixed student and start at the endpoint. These denote the original order, changing missing rows alone, changing ties alone, and changing both. For each order retain the full four-bit pattern. For a positive landing value the interaction is `J − E − T + B`. Its coefficient can range from −2 to +2. Group by changes relative to B, distinguishing all eight possibilities for which of E, T, J flip the original landing bit.

|E changed|T changed|J changed|Reading|
|---|---|---|---|
|no|no|no|No result change, even if an action moved|
|yes|no|yes|Only the missing-row intervention reproduces the joint change|
|no|yes|yes|Only the tie intervention reproduces the joint change|
|no|no|yes|Only the joint intervention changes the result|
|yes|yes|yes|Either single intervention and the joint intervention change it|
|yes|no|no|Adding tie changes undoes the missing-row effect|
|no|yes|no|Adding missing-row changes undoes the tie effect|
|yes|yes|no|The two single effects are both undone|

The first joint departure must be the earlier of the two separate departures, with the same evidence and action as the earlier one. If the first departure is on a missing row, J and E follow identical states until a tie changes their actions. The difference `J − E` therefore measures the effect of changing ties after that departure. Comparing this with `T − B` recovers the interaction on this flight. The reverse statement holds if the first departure is on a tie. Attribution by evidence at the first divergence is a different partition of the same total. None of these partitions are added to each other.

## Checks and costs

The input covers the same five SH and two SC arms, every bucket, member and split. Check every held-out 012 launch against its stored flag. Flights with no opportunity to change an eligible choice on their 012 path cannot depart under any of these priorities. Preserve those flights in all totals. Recompute flexible flights with independent scalar dynamics. Compare every divergence and the named outcome bits with the report event table, including unchanged results. Require identical weighted differences to the sealed per-split results for all three scopes. In addition to the algebraic identities above, test all legal masks at all three affordability levels and exercise each possible four-outcome class. Report no new inferential claim.

Work in memory, one guarded CPU batch at a time. Time only the designated first dyad in each panel before the complete read. Check the stop flag, memory, wall time, archive identity and output digests. Use only report data already needed for the public calculations. Do not create new raw records. A disagreement blocks the affected explanatory statement. Preserve the original estimates and investigate before reporting a mechanism.
