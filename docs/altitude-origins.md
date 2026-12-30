# Which starts have appeared before?

[中文](altitude-origins.zh-CN.md) · [Grid audit](../configs/altitude-grid.json) · [Historical sources](../configs/altitude-history.json) · [033 result](replication-results.md)

This inventory precedes evaluation of the trained policies on the new grid. Keep the existing NH students, their live and peer courses and the 40,000-step training endpoint. Change only the distribution of launch coordinates. Every student faces the same complete list of **394 feasible high launches**. Each bucket has weight one fifth.

| Launch heights | Candidates | Feasible | B1 | B2 | B3 | B4 | B5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1–16, full pool | 2,400 | 1,782 | 536 | 445 | 356 | 267 | 178 |
| 1–16, held out per split | — | 355 | 107 | 89 | 71 | 53 | 35 |
| 17–20, earlier transfer pool | 600 | 415 | 79 | 120 | 96 | 72 | 48 |
| 21 | 150 | 99 | 15 | 30 | 24 | 18 | 12 |
| 22 | 150 | 99 | 15 | 30 | 24 | 18 | 12 |
| 23 | 150 | 98 | 14 | 30 | 24 | 18 | 12 |
| 24 | 150 | 98 | 14 | 30 | 24 | 18 | 12 |
| **21–24, primary** | **600** | **394** | **58** | **120** | **96** | **72** | **48** |

At each altitude take the integer velocities −4 through +1 and fuel 0 through 24. Slack is the initial fuel minus the lowest fuel that permits a soft landing. B1 has at least 14 spare units, B2 has 9–13, B3 has 5–8, B4 has 2–4 and B5 has 0–1. The 206 infeasible high candidates remain in the audit. They have no policy score. Within buckets order starts by increasing height, velocity and fuel. The audit includes per-height minima in velocity order and a digest of all ordered lists.

## How the feasibility check works

The original [recursion](../autocurriculum/pools.py) minimizes total thrust. An independent [reverse search](../autocurriculum/altitude/reverse.py) starts from all 25 possible soft terminals. From a positive integer height, a soft contact has to arrive at height zero with speed −1. A successor with height y, speed w and fuel f reached by thrust a has predecessor **(y − w, w + 1 − a, f + a)**. Keep predecessors at heights 1–40 with at most 24 fuel. Breadth-first traversal to depth 24 gives a shortest successful duration for every feasible state and first thrust. For initial speed v and a successful duration t, adding up the velocity updates gives fuel used equal to t − 1 − v. This also checks the minimum from the original recursion.

The two methods agree for every candidate, including the feasible first actions and the empty action sets. A further [forward sweep](../tools/altitude_reachability.py) follows every legal action from all 600 high candidates, even after an unrecoverable choice. It visits 86,863 distinct state and remaining-time combinations and checks 239,087 transitions. Among those transitions, 18,579 lead from a feasible state to a failure terminal or to a state with no successful continuation. These are edges in the physics graph. No students enter these counts. Only offline diagnostics use the search.

## Historical coverage

The [catalog](../tools/altitude_catalog.py) traces all 159 runs indexed in [033](../versions/033/manifest.json). The 33 numbered inventories reference 350,187 records with repetition. Every reference matches the corresponding 033 hash. The two archived versions of the pool generator differ in the addition of the 17–20 transfer set. The [role audit](../tools/altitude_origins.py) checks the actual assignments against their generators, including the SC stress assignment.

- The 352 earlier assignments comprise 12 single assignments and 340 in eight registries. Reconstruct the three roles of 001 from its seed. The other 351 have 1,053 explicit practice, development and held-out files. Reconstruct another 108 roles from the 36 NH split seeds and three from the excluded PT01 pilot. Each list must match its archive or roster digest.
- The 12,780 NH held-out entries represent 1,780 distinct coordinates. Every one occurred on at least one SH held-out list. The 18 shift files all contain the same 415 launches at heights 17–20. The two fuel perturbations in 1148 each have 12,780 slots, including repeated or infeasible coordinates. Both retain the original heights at or below 16. Demo and stress examples were also checked.
- **Zero of the 394 high launches appear as assigned starts in these sources.** This is a finding about the audited inventories. It does not rule out reaching a high state during practice or updating a table row using a different fuel level. Both are counted separately after reconstruction.

A literal match needs interpretation. Across 957 different program and configuration contents in the archives, 125 coordinate-shaped triples match the high grid. They are 18 distinct values in the `fuel.cuts` lists of 11 other configurations. Those entries specify a fuel boundary at a height and velocity. All 18 have one unit of slack. Keep them in B5 and describe their influence separately. The selected [089 mapping](../configs/practice/089.json) uses its original energy formula throughout.

## Reproduction

From the repository root with Python 3.14 and the standard library, run one command at a time.

```sh
python -S -B tools/altitude_prior.py
python -S -B tools/altitude_origins.py
python -S -B tools/altitude_catalog.py
python -S -B tools/altitude_reachability.py --band all
python -S -B tools/altitude_pilot.py
```

The first command recomputes the original NH endpoint from 1150 and its sensitivity to omitting B5. The last uses constructed examples and the two excluded PT01 students, on practice and development only. It checks the regular and reference learners and the six-order failure diagnostic without evaluating NH on the new grid. Historical file timestamps and local working copies are outside this public audit.
