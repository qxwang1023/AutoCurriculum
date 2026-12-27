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

## What happened at the last checkpoint?

The [audit](../tools/orders_swaps.py) checked 1,278,384 arm-specific positions and all 22,774 changed paths. The 2,354 positions with different outcomes under different common priorities all changed exactly twice along the cycle. There were zero cases with four or six outcome changes. The leading digit alone cannot explain all outcomes.

| SH arm | Has multiple choices | Varies across six | Top digit sufficient among varying cases | Needs lower priority information |
|---|---:|---:|---:|---:|
| 1127 on 089 | 515 | 492 | 366 | 126 |
| Peer on 089 | 635 | 478 | 350 | 128 |
| Fixed on 089 | 729 | 440 | 308 | 132 |
| 1023 on 089 | 626 | 483 | 353 | 130 |
| 1127 on 1104 | 376 | 367 | 240 | 127 |

In SC only the 94 vulnerable height-15 successes on 1104 varied. All 94 depended on the leading digit alone. Among the other SC positions 20 had multiple choices. None changed outcome.

### The same swap can affect the two comparisons differently

Each number is the gap after the swap minus the gap before it in percentage points. The two middle columns split the 1127 minus peer change on 089 by evidence at the first actual departure. The last column changes the map under 1127, in the 1104 minus 089 direction. Each column sums to zero before rounding.

| Edge | 1127 minus peer | Missing first | Tied first | 1104 minus 089 |
|---|---:|---:|---:|---:|
| 012→021 | 0 | 0 | 0 | 0 |
| 021→201 | −0.012174 | −0.010302 | −0.001872 | +0.057053 |
| 201→210 | +0.000794 | 0 | +0.000794 | −0.005556 |
| 210→120 | +0.000509 | +0.003145 | −0.002636 | −0.091060 |
| 120→102 | −0.000255 | 0 | −0.000255 | −0.004223 |
| 102→012 | +0.011126 | +0.007682 | +0.003444 | +0.043786 |

The 012→021 edge changes six live and 58 peer trajectories on 089, all on tied rows. None changes a landing. The 201→210 edge loses 120 landings in each primary arm following a first difference on a missing row with exactly one fuel unit. Those terms also cancel after weighting. An additional peer landing lost after a tied decision produces the net movement.

### One overlapping loss accounts for the 201 interaction

In the primary 201 comparison, 203 live and 189 peer landings were lost under the missing-only and joint changes but retained under the tied-only change. A further 169 live and 167 peer landings were lost under the tied-only and joint changes but retained under the missing-only change. Exactly **one** peer launch failed in all three interventions after landing under 012. No position in either arm required the joint change alone. These disjoint groups give 372 and 357 losses.

The overlap is SH04, peer student 6269598473, B5 index 17, start (9, 1, 4). The original first move coasts from a three-way tie. Following the three alternative links gives the same failure through different decisions.

- [Ties only](../report/orders.html?lang=en#split=SH04&arm=peer&seed=6269598473&b=5&i=17&frame=20&scope=tie&order=201) changes tick 1 from 0 to 2. That step already removes every possible landing.
- [Missing only](../report/orders.html?lang=en#split=SH04&arm=peer&seed=6269598473&b=5&i=17&frame=20&scope=empty&order=201) keeps the original first action. At (9, 0, 4) on tick 2, an unallocated row gives a switch from 0 to 2. That action loses reachability.
- [Both](../report/orders.html?lang=en#split=SH04&arm=peer&seed=6269598473&b=5&i=17&frame=20&scope=both&order=201) changes tick 1 and loses the same landing once.

The peer's four bits B, E, T, J are 1, 0, 0, 0. Its interaction is +1. The paired gap subtracts the peer, giving **−100 / (36 × 20 × 5 × 35) = −0.0007936508 percentage points**. This explains a nonzero interaction while the later-action term at 201 is exactly zero. Under 102, 15 live and 22 peer cases instead required changes to both types of row, and the one overlapping peer case remained. The interactive table separates the two patterns and links each to three replays.
