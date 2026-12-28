# Reading the 032 tables

[Study design](retention-protocol.md) · [Binary layout](retention-format.md) · [Offline replay](../report/retention.html#lang=en) · [All statistics](../report/retention.json) · [Delivery hashes](../report/retention_index.json)

The observations are synthetic. An ordinary position is a split, student seed, bucket and original start index. A probe at a different time or under a different priority order reuses that position. A physical coordinate can occur in more than one split. The same seed identifies the two matched students across arms. Each table identifies the scale on which its integers can be combined.

## Denominators

Each SH arm has 36 splits × 20 students × 355 starts, or 255,600 positions. The buckets have 107, 89, 71, 53 and 35 starts per student. The bucket weights are all one fifth. A position in the smallest bucket carries more mass than one in the largest. Counts of positions with a property and their weighted rates answer different questions.

Let L be the least common multiple of the five widths. A position in a bucket of width m gets L/m units. The single-student denominator is 5L, the single-split denominator is 100L and the full denominator is 3,600L. Divide a numerator by the matching denominator and multiply by 100 to get a percentage. Use the same conversion for percentage-point differences. A normalized area multiplies the matching denominator by 40. There are 20 adjacent pairs of checkpoints, each contributing the sum of its two endpoints. Integer signs are evaluated before rounding.

At a checkpoint, **J** requires the same person to land from the same launch under all six fixed orders. **S** requires J there and at every subsequent saved checkpoint. Each arm's denominator includes positions that never meet the condition. At the last frame J and S must coincide for every position. The registered contrast compares live and peer under the same fuel map, 089. The clock represents a fixed lesson schedule. SC compares maps and never enters the ordinary denominators.

## Tables

All CSVs are UTF-8 with comma separators and a header. The twelve decimal places in a column ending in `_pp` are for cross-checking arithmetic. For exact calculations read the numerator and denominator. A blank means that a quantity does not apply or an event was absent, as specified below. No unverified flight is assigned a score.

|Download|Meaning|
|---|---|
|[Curves](../report/retention_curves.csv)|SH or a single bucket, J or S, step and comparator. For each paired population, a and b count successes, a_only and b_only count discordances. Both and neither complete the partition. Area rows have blank steps. Only the live–peer SH final J row is primary. Interval endpoints are in the numerator's units. The S area interval is descriptive.|
|[Splits](../report/retention_splits.csv)|One row per split and step, in original weighted units. The first columns after steps are J and S by arm and their matched overlaps. The omission columns at 40,000 remove that entire split. They use 35 remaining splits.|
|[Individual orders](../report/retention_margins.csv)|The six separate 031 rates at each step alongside the new intersection, arm minima, minimum paired difference and per-arm excesses over J. Final sign counts and simultaneous bounds retain the original 031 scope and units.|
|[Students](../report/retention_students.csv)|Paired final rates and one signed S area per student. The six order columns are final gaps. Fields ending in `_n` count unweighted discordant launches. Each nonempty link opens one of those positions at the endpoint.|
|[Events](../report/retention_events.csv)|Event totals by arm. The bucket and slots columns are counts. Units are weighted. A position can have several different events. Each row counts each affected position at most once.|
|[Event times](../report/retention_attainment.csv)|Counts by first success, first and last downward transition, first recovery after loss or durable onset. A blank step with `no_event=1` includes everyone lacking that event. The initial checkpoint has step zero.|
|[Paired onsets](../report/retention_onsets.csv)|Joint distribution of first and sustained success times across live and peer. A blank in one arm means that arm never attained the event. Only nonempty cells are emitted.|
|[Control profiles](../report/retention_mechanisms.csv)|At 6,000 and 40,000, each side has four indicators for the original 012 result and the all-order intersections under empty-only, tie-only and the joint rule. Absent profiles have zero frequency.|
|[Early to final](../report/retention_transitions.csv)|The two arms' J indicators at 6,000 and 40,000, linked by exact position. Each row is an observed combination. No resampling or restriction to early successes.|
|[Coordinate omissions](../report/retention_omissions.csv)|Remove every occurrence of a coordinate across splits, retaining every student. Renormalize only the affected bucket. The remaining gap fraction is reduced to lowest terms. Changed splits include transitions to or from zero.|
|[Smaller launch panels](../report/retention_sparse.csv)|For each draw, take prefixes of the same random permutation of each split and bucket. Share across students, arms and orders. Use width 1, 5 or 15 per bucket. A sign count is over 36 splits within the draw.|
|[Order subsets](../report/retention_subsets.csv)|Excess successes from a single order over the full intersection. List all smallest subsets reproducing every observed slot. A vertical bar separates alternatives. A blank exception link means no extra 210 pass. For S an exception opens the checkpoint witnessing failure at or after the row time.|
|[Replay addresses](../report/retention_cases.csv)|Selected starts with first action differences, event times, relative links and a digest of the exact case JSON. The focus arm is the one of interest in the comparison. A missing action difference means identical actions.|
|[Challenge](../report/retention_sc.csv)|96 students per map, two designated starts each. Height-specific counts and passing both on the same student. The `_S` columns require every later checkpoint. Live is 1127 on 089. Joint is 1127 on 1104.|

## Naming and units in the JSON

- `summary.evidence` is the scientific [completion index](../runs/1149/index.json). Its ordered-word digest covers the reconstructed outcomes before reduction. The relative weights above apply to the integer estimates under `summary`. The `unweighted_counts` and SC tables declare their separate denominators.
- `summary.curves` contains the split vectors and paired partitions. The `clock_` prefix compares live with clock. The endpoint is also stored under `primary`, including the practice gate, minimum win count, bootstrap interval and decision. The `old_endpoint` bounds belong to the original six-order analysis. The `mechanisms` changes use 012 as reference. The interaction is joint minus empty-only minus tie-only plus 012.
- `diagnostics.final_groups` and `common_timing` store counts, weighted units and signed area contributions. The latter always divide by the original full area denominator, even in the common-success group. `paired_onset` stores the frame indices from 0 through 20, with 21 reserved for an absent event. The CSV represents that code with an empty time field.
- `diagnostics.timing` lists the four disjoint statuses at every frame. Contributions already include the minus signs for the two loss terms. The two subperiods share one boundary. See the [timing identity](retention-time.md).
- `diagnostics.grid` recomputes coverage using every second and every fifth checkpoint. Within each arm `by_time` counts extra held positions in weighted units, `slots` counts affected launches once and `units` gives their weighted mass. The three areas, hidden-loss component and integration component use the same full area denominator. See the [coarse grid check](retention-grid.md).
- `diagnostics.influence` reports positive and negative mass separately. The negative mass and extreme are given in magnitude. The student and split numerator scales are comparable only after using their own denominators. `all_starts` counts the students who passed all 355 starts in each arm. `mixed` cross-tabulates whether each student has any live-only and any peer-only launches.
- `diagnostics.subsets.rows` includes the nonempty success-mask frequencies as triples of integer mask, unweighted count and weighted mass. Bit 0 is 012 and bit 5 is 210. For S the mask is an intersection over the remaining frames. `common` requires the same shortcut to work in every included row. These are [post hoc observations](retention-orders.md).
- `diagnostics.empirical` describes reusing the same observed split vectors. Ordered-draw multiplicities can exceed the integer precision of a browser and are stored as decimal strings. `total` is 36 raised to the 36th power. In each law, `error` measures the maximum rounding slack in summed numerator units. The lower and upper quantile bounds share one denominator. The original sampled interval remains the reported interval.
- The outer `digests` commit to the summary, diagnostics and the three ordered intermediate lists used to render the student, omission and sparse tables. Recompute them by streaming frozen records. The external index authenticates individual file bytes. The embedded downloads contain those same bytes.

## One address on two interfaces

The commands below read the signed report and reconstruct the two original policies from their archives. They do not use a saved list of actions.

```console
python run.py retention case --example help
python run.py retention case --example harm --json
```

The URL fragment, command and JSON use the original student seed. Buckets start at one. Start indices and frame indices start at zero. Flight actions start at one. Within each selected frame the JSON includes all six paths for both arms and the first tick where their selected actions differ. The history arrays contain the full 21-point series. A null time means the event never occurred. The page's current-case CSV instead has one row per arm and frame. Its `first`, `loss`, `recovery` and `durable` columns indicate events at that checkpoint. For the case digest use compact sorted UTF-8 JSON before the optional trailing newline.
