# Reading the 033 exports

[中文](replication-tables.zh-CN.md) · [Open the offline report](../report/replication.html#lang=en&to=evidence) · [Design](replication-protocol.md) · [Binary evidence and replay](replication-records.md) · [Exporter](../autocurriculum/replication/tables.py)

The offline page offers ten CSV tables and the [study JSON](../report/replication.json). A separate button in the player exports the current flight comparison. The [publication index](../report/replication_index.json) records the digests of the ten tables, the JSON and the page. Save the original UTF-8 text. In a spreadsheet, import `priority` as text so `012` retains its leading zero. Use an integer reader for exact signs and products of large numerators.

## Reproduce the interval from one download

Save [the split table](../report/replication_splits.csv). With CPython 3.14 in its folder, this code prints the point estimate, two nominal 95% interval limits, then counts of wins, ties and losses. A positive difference favors live 1127 on map 089. The seed and index digest are in the [registered design](../configs/replication.json).

```python
from csv import DictReader
from hashlib import sha256
from math import lcm
from random import Random

with open("replication_splits.csv", encoding="utf8", newline="") as source:
    rows = list(DictReader(source))
if [r["split"] for r in rows] != [f"NH{i:02d}" for i in range(1, 37)]:
    raise ValueError("Expected all 36 splits in enrollment order")
unit = 100*lcm(107, 89, 71, 53, 35)
deltas = []
for r in rows:
    live, peer, gap, scale = (int(r[k]) for k in ("live", "peer", "delta", "denominator"))
    if not (scale == unit and 0 <= live <= scale and 0 <= peer <= scale and live-peer == gap):
        raise ValueError(r["split"])
    deltas.append(gap)

rng = Random(2612281149)
draws = sha256()
sums = []
for _ in range(64000):
    indices = rng.choices(range(36), k=36)
    draws.update(bytes(indices))
    sums.append(sum(deltas[i] for i in indices))
if draws.hexdigest() != "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f":
    raise ValueError("Unexpected resampling stream")
sums.sort()
for value in (sum(deltas), sums[1599], sums[62400]):
    print(f"{100*value/(36*unit):+.6f} pp")
print(sum(x > 0 for x in deltas), deltas.count(0), sum(x < 0 for x in deltas))
```

This reproduces the arithmetic conditional on the supplied table. A valid confirmation also requires a verified archive, the **pooled** practice match, a strictly positive lower limit and at least 27 positive splits. The table alone cannot authenticate its own inputs or reconstruct that pooled match. For verification against the released binary counts run `python -S -B tools/replication_endpoint.py --report` in the repository.

## Units

For a student at a given launch, the success indicator `J` is one if all six orders land. The condition is applied to the same student, start, arm and checkpoint before any averaging. `S` is one if `J` is one there **and at every later checkpoint**. Both use all slots, including final failures. At 40,000 steps they coincide.

Put `L = lcm(107, 89, 71, 53, 35)`. A success in a bucket of width `n` contributes `L/n` units. The denominator for one student is `5L`, for a split `100L`, and for NH `3600L`. Multiply a fraction by 100 to obtain percent, or percentage points for a difference. `early` and `final` are at 6,000 and 40,000 steps. `area_J` and `area_S` use trapezoids on the 21-point grid. The two endpoints have weight 1 and the other 19 have weight 2, so the denominator is 40 times the corresponding rate denominator.

For example, one additional live success in B5 contributes `100/(36×20×5×35)` points to the full contrast. A change in B1 has a smaller weight because its 107 launches share the same bucket mass. Dividing a net count by 255,600 instead answers the question for equally weighted student–start positions.

## Which table answers which question?

|Table|Unit of a row|Reading the columns|
|---|---|---|
|[Splits](../report/replication_splits.csv)|One of 36 NH splits|Integer arm totals and difference, early and sustained-area differences, student signs and six practice statistics. `matched` is local to that split.|
|[Curves](../report/replication_curves.csv)|Checkpoint or integrated area within a panel and comparison|44 rows per comparison. `steps` is blank for areas. `SH` and `NH` are separate panels. `other` identifies peer or clock.|
|[Students](../report/replication_students.csv)|One of 720 NH identities|`member` runs from 1 to 20, `dyad` from 1 to 10. `partner` is the other seed. For each arm use `denominator` for rates and `area_denominator` for areas.|
|[Buckets](../report/replication_buckets.csv)|Bucket, measure and comparison|Within one bucket use `720×width` slots, scaled by 40 for an area. Average five **rates** with equal weights.|
|[Orders](../report/replication_orders.csv)|Scope, checkpoint, comparison and priority|Six individual orders and `all_six`. A rank equals 1 plus the number of strictly larger paired gaps at that scope and checkpoint. Joint rows have no rank.|
|[Events](../report/replication_events.csv)|One event, panel and arm|`slots` counts positions. `B1` through `B5` sum to that count. `units/denominator` gives the five-bucket rate. A position can have several events.|
|[Coordinates](../report/replication_coordinates.csv)|One of 1,780 distinct NH coordinates|`copies` counts splits sharing this launch. The two one-sided counts are raw final positions across those splits. `prior` marks the three cases selected from SH.|
|[Omissions](../report/replication_omissions.csv)|One split or one intact dyad removed for one measure|36 splits and 360 pairs each have four rows. A split deletion leaves 35 votes. A pair deletion leaves 18 students in that split and 36 votes.|
|[Exposure](../report/replication_exposure.csv)|Group and unit within a classification|Read one classification and one unit at a time. `slots` counts positions. `mass` uses the original integer weights. Both include positions where both arms pass and positions where both fail.|
|[Examples](../report/replication_cases.csv)|One case, arm and fixed priority|Twelve rows per selected case. `bucket` starts at 1, `index` within that bucket at 0. `ticks` is flight length, `steps` is training time.|

In the curves, buckets and orders tables, `control` is the numerator for the arm named in `other`. `delta_01` through `delta_36` sum to `delta`. To express one split as a rate difference, divide its column by one thirty-sixth of the row denominator. Suffix 01 means SH01 or NH01 according to the panel. It does not pair different cohorts.

## Details that change the interpretation

**Student histories.** `B5` and `worst` use the final B5 rate and the student's lowest final bucket rate. `decline` first finds each bucket's own peak and subtracts its final rate, then averages the five drops. `first_three_steps` gives the beginning of the first run of three observed weighted `J` rates at or above 80%. Add 4,000 steps to find the first time this run could be confirmed. A run starting at 36,000 is confirmed at 40,000. `unattained` keeps students who never met this rule.

**Concentration.** Suppose a student gains one B5 success and their partner loses one B5 success, with everything else unchanged. The student contributions are +1/126,000 and −1/126,000 of the panel rate. The pair contributes zero. Always cancel within the unit being ranked, then order each side separately. Ties keep enrollment order for splits, pairs and students, numeric order for buckets, and lexicographic order for launches. For an odd total of five integer units, reaching half requires at least three. The [CSV check](../tools/replication_concentration.py) reconstructs the ranks for all five groupings at both checkpoints and for both areas. Run `python -S -B tools/replication_readings.py` to include it in a comparison with the bilingual tables.

**Scope.** `both` uses the chosen priority at every empty or tied row. `empty` varies only empty rows and `tie` only tied rows. The unchanged type uses 012. The priority stays fixed within a flight. At each new physical state the frozen policy is queried again.

**Events.** `ever` and `never` partition all positions. `lost` counts a position once if it went from success to failure on adjacent frames. `recovered` requires a later success. `lost_again` requires at least two losses, even if recovery followed. `unattained` counts all final failures. It equals `never` plus `lost_no_recovery` plus `recovered_then_failed`. The last group failed at the endpoint after at least one recovery. The [study JSON](../report/replication.json) also gives the weighted transitions at each checkpoint in `analysis.timings`, where repeated losses count separately.

**Deletion.** A coordinate's `*_contribution` is in units of the **original** denominator for that measure. The sum across coordinates is the full contrast numerator. The separate fraction `*_remaining_delta / *_denominator` is reduced after removing all copies of the coordinate and restoring equal weight within each affected bucket. This result usually differs from simply subtracting the contribution. `*_changed_splits` lists every split whose exact sign changed, including changes to or from zero. No deletion alters the primary data.

**Exposure.** The two parts of a `visits` label are live and peer in that order. `exact` means a paid decision at that state. `alias` means the same 089 policy row was used at another fuel level only. `absent` means no row. For `tape`, distinguish extension of the student's own received tape, extension of just the partner's, and neither. `member_order` distinguishes the first seed, which supplies the shared proposal streams, from the second. `delta/full_denominator` is a contribution to the original mean. A within-group rate uses `total` instead. Post-training labels cannot establish a causal mechanism.

**Trajectories.** `first_from_012` and `first_between` are the first different actions relative to 012 in that arm and between arms at the given priority. `fatal` is the first chosen thrust after which no physically possible continuation can land. Tick numbers start at 1. An absent tick is blank. `strict` requires a unique stored maximizer throughout. An empty row with no fuel forces coasting but still fails this stricter test. See `examples` in the JSON for states, masks, actions and physically viable alternatives.
