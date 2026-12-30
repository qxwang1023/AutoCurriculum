# Reading the six 034 tables

[中文](altitude-tables.zh-CN.md) · [Commands and binary layout](altitude-records.md) · [Registered diagnostics](../configs/altitude-diagnostics.json) · [Exploratory analyses](../configs/altitude-exploration.json)

## Start with the denominator

`NH` contains the 36 splits from 033. `SH` is the earlier panel, reported separately. Each panel has 720 paired student slots. Each student tries the same launch under six fixed action priorities for each schedule. One student and launch make a position. The binary response is one if all six flights land softly. Each position has two responses, `live` and `peer`.

| `band` | Heights | Starts per person | B1 through B5 per person | Evaluation set |
|---|---|---:|---|---|
| `original` | 1–16 | 355 | 107, 89, 71, 53, 35 | Each split's own sealed tasks |
| `bridge` | 17–20 | 415 | 79, 120, 96, 72, 48 | All feasible starts, a historical reference |
| `high` | 21–24 | 394 | 58, 120, 96, 72, 48 | All feasible starts in this extension |

Positions have equal weight within a bucket. Each bucket receives a fifth of the total. The high panel has 720 × 394 = 283,680 actual positions and a weighted denominator of 150,336,000 for both arms. **Raw counts, weighted numerators and percentages have different units.** Read integer fields with Python integers or equivalent precision. Some exceed the safe range of spreadsheets or JavaScript numbers.

`report/altitude_index.json` lists byte lengths, digests and table row counts. The six ASCII CSV files use commas and LF line endings. The offline downloads use the same bytes. Percentages are rounded once to nine decimal places, ties to even. Use integers for arithmetic. Positive gaps favor live. `P012` gives priority to 0, then 1, then 2 among eligible choices.

## Rates and sensitivity

- **`altitude_rates.csv`** uses the key `cohort,band,measure,condition,value`. The only primary row starts with `NH,high,all_six,all` and has a blank `value`. Each `one_order` row uses just one priority. `live` and `peer` are weighted numerators. `delta` is their difference. Divide each by `denominator` and multiply by 100 to obtain the two rates and the gap in percentage points. `wins,ties,losses` count signs of integer split gaps. `low,high` share the point estimate's denominator. `low_pp,high_pp` are in percentage points.
- Height, velocity and joint slices pool eligible positions within each bucket and then give the five buckets equal weight. Fuel and slack slices condition the original position weights on the designated level. Joint values look like `(21|-4)`. An `unavailable` entry of `empty_bucket` indicates a missing required bucket. `empty_condition` indicates no positions. A blank estimate, sign count or interval has no numerical value.
- **`altitude_omissions.csv`** drops one condition per row. Dropping one bucket gives each of the remaining four a quarter. Coordinate exclusions remove the same starts across students and renormalize within each bucket. Dropping one reciprocal `dyad` gives the 18 remaining students in that split equal weights and keeps its 1/36 share. Dropping a split gives each of the 35 remaining splits equal weight. `removed_coordinates` applies to task exclusions. Dropping a fuel level with no feasible starts returns the original estimate. `other_map_cutoffs` removes 18 coordinates referenced as cut points in other fuel maps.
- **`altitude_coordinates.csv`** has one row for each feasible high launch per panel. Every row has `n` of 720. The two arm columns here are head counts. `both`, `live_only`, `peer_only` and `neither` are mutually exclusive and exhaustive. `both_zero` is the subset of `neither` where all twelve flights fail.

This example reconstructs the primary point estimate and the role of the fifth bucket from the coordinate file alone.

```python
from csv import DictReader
from fractions import Fraction
from pathlib import Path

with Path("report/altitude_coordinates.csv").open(encoding="ascii", newline="") as f:
    rows = [r for r in DictReader(f) if r["cohort"] == "NH"]
gaps = []
for j in range(1, 6):
    cells = [r for r in rows if int(r["bucket"]) == j]
    net = sum(int(r["live_only"]) - int(r["peer_only"]) for r in cells)
    gaps.append(Fraction(net, sum(int(r["n"]) for r in cells)))
for value in (sum(gaps)/5, gaps[4]/5, sum(gaps[:4])/4):
    print(float(100*value))
```

The three values are the total gap, the fifth bucket's contribution and the four-bucket gap after removing it, all in percentage points. The first equals the second plus four fifths of the third.

## First irreversible actions

- **`altitude_pairs.csv`** gives paired outcomes under `paired` and the two arms' launch exposure under `launch`, live first. `n` is the raw count and `weight` sums the position weights. Fields ending in `_weight` give weighted numerators for passing or for joint zero success. Each `contribution_pp` uses the full band denominator. Rows within one partition sum to the total gap.
- **`altitude_losses.csv`** classifies each failing flight by its first transition from feasible to infeasible. `flights` counts failed flights. `weighted_flights` includes the position weights. When k orders fail at one position, each receives 60/k `units`. `weighted_units` also includes the position weight. Each failed position therefore counts once.
- Failure credit uses **peer minus live**. Divide `net_units` by `mass_denominator` and multiply by 100 for the contribution to the live success advantage in points. The denominator is 60 times the full weighted denominator. Each `partition` adds up separately to the same gap. Adding the `tick` and `row` partitions together would count failures twice. Joint failures cancel in total, even if they occur at different times or for different reasons.
- `row` distinguishes `absent`, `tie` and `unique`. The `practice` field describes the state just before the irreversible action. `exact` means the student acted in this precise state during practice under this arm. `alias` means only the fuel-bin row was shared. `absent` means even that row was missing. `initial_practice` refers to the launch state. Exposure is a post-training quantity. `safe_alternative_in_choice_set` indicates that an eligible choice could preserve a route to success. The subsequent policy may still fail.

A separate question concerns the earliest time any priority makes all-six success impossible. In `altitude.json` navigate to `panels.NH.bands.high.timing`. Rows of `joint` contain the live tick, peer tick, count and weight. Zero denotes all-six success. A positive value is the earliest irreversible tick among failing orders. `opportunity.physical_first` gives the earliest possible loss under any legal sequence. Distinguish this physical limit, the observed minimum and the shared failure credit. See the [landing bounds](altitude-clearance.md).

## Exploratory quantities

`panels.NH.exploration.shared` restricts attention to high positions where neither passes. `overlap` counts priorities that fail on both arms. Zero means both arms have failures, with no common failed priority. Six means all twelve flights fail. Each row contains the count and weight of positions followed by the count and weight of the joint-zero subset. `prefix` assigns a position once using the first matching rule across all shared failed orders.

1. Use `empty_prefix` when some common priority encounters only absent rows on both sides up to and including its first irreversible action.
2. Otherwise use `same_action` if any common priority has matching actions through the loss. The same actions reach the same state and rule out a soft landing on the same tick.
3. Otherwise use `boundary_split` if the first different action under any common priority occurs at the earlier loss.
4. Use `early_split` for all remaining positions with common failures. Every such priority differs before either loss. Use `disjoint` when no priority fails on both sides.

`live_tick`, `peer_tick` and `either_tick` take the earliest loss on one or either arm across all orders. `same_tick` and `empty_tick` take the first qualifying tick among common failures with identical actions or two entirely blank prefixes, respectively. Zero means no such priority. The earliest common failure can occur later than either arm's first loss. The SH panel has the same fields.

**`altitude_curves.csv`** gives 21 snapshots per arm, 2,000 steps apart. `all_six` is the intersection and `any_six` the union. `first` records the first sampled all-six success. `gain` and `loss` compare adjacent snapshots. Previous intersection plus gains minus losses gives the current intersection. The comparison before frame 0 uses the empty set. These columns are weighted numerators. They cannot reveal changes between snapshots.

`panels.NH.exploration.changes` and the separate SH entry subtract the original and bridge estimates from the high estimate within each split. The four columns in each `bands` row are the two full numerators followed by their two B5 contributions, all on `split_denominator`. The `against` section resamples the same 36 whole splits for both rates, the gap, the fifth bucket's contribution and the gap without the fifth. Task composition can change across bands.

`exploration.matched` follows the 98 starts at height 24 across heights 17 to 24 for the same person and initial velocity. `fuel` holds initial fuel fixed and `slack` holds fuel above the minimum fixed. Both retain the bucket weights at height 24. The 256 rows of `paths` are indexed by a bit pattern. The low bit is height 17 and the high bit height 24. A set bit indicates all-six success. A change from 0 to 1 at an adjacent higher level marks a recovery. Both designs use 70,560 student and anchor combinations with a weighted denominator of 9,072,000.

These exploratory comparisons leave the registered decision unchanged. Run `python -S -B tools/altitude_downloads.py` to check the files and arithmetic. Individual flights require the sealed procedure and original seeds. The marginal tables alone cannot recover them.
