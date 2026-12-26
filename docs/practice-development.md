# Practice selection on U, W and Y

[Protocol](practice-protocol.md) · [Assignment](../runs/082/manifest.json) · [Fuel choice](../runs/094/choice.json) · [Teacher choice](../runs/120/choice.json)

All tables on this page use development starts. A student has 40,000 paid steps. Each of U and W has six partitions of eight student seeds. Y has eight partitions of eight. Partners share assignment randomness. The fixed and live arms use paired student seeds. Group sizes remain equal, including failures. No outcome in this note comes from R. The following links lead to exact measurements and hypotheses.

## From coarse groups to a moving boundary

At a fixed height and velocity, 048 separates 0, 1 and 2 units of fuel, shares 3 through 5 and shares 6 upward. Among starts leading to a first irreversible error, the [U trace](../runs/083/support-baseline.json) records both exact experience and arrivals from other reserves. Many visits to a row need not cover the reserve of the missed case.

The new comparison uses only visible quantities. For 089 the group is the fuel itself below four. Otherwise the group is four when **(f + 2)² < 4h + 2v² + 1** and five at or above the boundary. Integer calculations fix the equality convention. Height and velocity still identify separate rows. No feasibility query or candidate move enters this formula. These integer scales are empirical choices for this toy, without a claim of physical optimality.

|Panel|Run|Change|Area|End %|Strict count|Ties|Unvisited|
|---|---|---|---:|---:|---:|---:|---:|
|U|[083](../runs/083/results.json)|013|0.932638|98.2779|96|12|37|
|U|[083](../runs/083/results.json)|048|0.951346|99.2619|62|0|0|
|U|[084](../runs/084/results.json)|[084](../configs/practice/084.json) Bias 0|0.960192|99.5238|40|0|0|
|U|[085](../runs/085/results.json)|[085](../configs/practice/085.json) Bias 4|0.960242|99.4524|46|0|0|
|U|[086](../runs/086/results.json)|[086](../configs/practice/086.json) Bias 2|0.961333|99.5357|39|0|0|
|U|[087](../runs/087/results.json)|[087](../configs/practice/087.json) Bias 1|0.961170|99.6071|33|0|0|
|U|[088](../runs/088/results.json)|[088](../configs/practice/088.json) Share 2|0.960893|99.5833|35|0|0|
|U|[089](../runs/089/results.json)|[089](../configs/practice/089.json) Separate 3|0.961218|99.5595|37|0|0|
|U|[090](../runs/090/results.json)|[090](../configs/practice/090.json) Cap at 6|0.959859|99.5000|42|0|0|
|U|[091](../runs/091/results.json)|[091](../configs/practice/091.json) Bias 3|0.960119|99.4405|47|0|0|
|U|[092](../runs/092/results.json)|[092](../configs/practice/092.json) No speed term|0.931637|96.4146|350|0|0|
|U|[093](../runs/093/results.json)|[093](../configs/practice/093.json) Half speed weight|0.946626|98.1877|164|0|0|
|W|[094](../runs/094/results.json)|048|0.951988|99.1905|68|0|0|
|W|[094](../runs/094/results.json)|[089](../configs/practice/089.json)|0.962667|99.6786|27|0|0|
|W|[094](../runs/094/results.json)|[087](../configs/practice/087.json)|0.961953|99.6667|28|0|0|
|W|[094](../runs/094/results.json)|[088](../configs/practice/088.json)|0.962636|99.5952|34|0|0|

The U leader 087 moved behind 089 on W. Removing velocity in 092 wasted much of the gain. Exposing each method to exactly one W-selected representation avoids crediting a teacher for changing its student's state encoding. All counts are event counts. The registered strict rate weights buckets equally.

## How decisions use evidence

First sample a bucket from the fixed profile. Advance its ordinary proposal even if it will be replaced. Only when the gate opens, sample eight distinct training IDs from the bucket, unless a variant specifies another width. The first candidate with the lowest priority cost wins. An unopened ID costs −1. Its coordinates are unknown to the selector. On the first completed flight record the ID's row. Intermediate states add evidence to their rows on every completed flight.

In 106, 111 and 113, before 8,000 paid steps, cost −2 takes priority. A row qualifies when it has no credit itself but has a recorded transition to a row that now has credit. A soft touchdown credits its last pre-action row. A recorded step to a previously credited row credits the predecessor. Process the steps of each completed flight in forward order. A transition observed before its successor gained credit can therefore warrant another practice flight. There is no retrospective search, read of the value table or hypothetical action. A link between pooled rows gives no guarantee for the exact reserve of a new launch.

The ordinary cost is the count of earlier zero-thrust actions at this row. This favors more opportunities to learn about coasting. The student remains free to burn fuel. The intervention gate is 55% for 106 and 113 and 50% for 111. After 8,000 steps, 113 doubles the cost for known rows unless a coast at that row previously occurred in a successful flight and the most recent nonexploratory action there was a burn. Even then a landing can depend on the reserve. The cue is observational and never tells the student which action to take.

## All teacher trials

The four differences are area and end over the paired peer tape, then over the common clock. End differences and the largest whole-run clock step gap are in percentage points. Scores penalize poor partitions before ranking. Matched designs rank ahead of designs that fail the practice checks. The [exact development order](../runs/120/decision.json) also gives the three weakest partition means for each component.

|Panel|Trial|Change|Peer area|Peer end|Clock area|Clock end|Step gap|Matched|Score|
|---|---|---|---:|---:|---:|---:|---:|---|---:|
|U|[101](../configs/practice/101.json)|All IDs|-0.000609|-0.0476|-0.000271|+0.0476|1.487|yes|-0.000684|
|U|[102](../configs/practice/102.json)|Harmonic count|+0.000835|+0.0833|+0.000926|+0.1429|0.997|yes|+0.000477|
|U|[103](../configs/practice/103.json)|Coast count|+0.000810|+0.2143|+0.001370|+0.2619|1.365|yes|+0.000773|
|U|[104](../configs/practice/104.json)|Weakest action|-0.001201|-0.1429|-0.000656|-0.0119|0.984|yes|-0.001465|
|U|[105](../configs/practice/105.json)|40% gate|-0.000140|+0.0357|+0.000708|+0.1548|0.932|yes|+0.000072|
|U|[106](../configs/practice/106.json)|Recorded successor|+0.002219|+0.1905|+0.002508|+0.2857|1.381|yes|+0.001774|
|U|[107](../configs/practice/107.json)|Width 16 early|+0.000378|-0.0357|+0.001700|+0.1667|1.432|yes|-0.000156|
|U|[108](../configs/practice/108.json)|No link test|-0.000018|+0.0238|+0.001610|+0.1548|1.358|yes|+0.000021|
|U|[109](../configs/practice/109.json)|4k switch|+0.001994|+0.0595|+0.002302|+0.2024|1.356|yes|+0.000803|
|U|[110](../configs/practice/110.json)|Harmonic late|+0.001096|-0.0238|+0.001394|+0.1071|1.140|yes|-0.000016|
|U|[111](../configs/practice/111.json)|50% gate|+0.001491|+0.0952|+0.001853|+0.2500|1.306|yes|+0.001016|
|U|[112](../configs/practice/112.json)|Disagreement ×4|+0.002005|+0.0833|+0.002006|+0.1667|0.566|yes|+0.000791|
|U|[113](../configs/practice/113.json)|Disagreement ×2|+0.001981|+0.1786|+0.002346|+0.2381|0.805|yes|+0.001480|
|U|[114](../configs/practice/114.json)|Extended search|+0.001779|+0.0595|+0.003674|+0.2262|1.383|yes|+0.000985|
|U|[115](../configs/practice/115.json)|Search to 2k|+0.001585|+0.0476|+0.002941|+0.2381|1.395|yes|+0.000880|
|U|[116](../configs/practice/116.json)|Low reserve|+0.002460|+0.0476|+0.003187|+0.1905|1.622|no|+0.000958|
|U|[117](../configs/practice/117.json)|Low with burn|+0.002498|+0.0595|+0.003456|+0.2262|2.118|no|+0.001111|
|U|[118](../configs/practice/118.json)|Search and ×2|+0.002365|+0.0595|+0.003200|+0.1548|0.964|yes|+0.000828|
|Y|[106](../configs/practice/106.json)|Independent|+0.001429|+0.0714|+0.002684|+0.2321|1.014|yes|+0.000938|
|Y|[113](../configs/practice/113.json)|Independent|+0.001575|+0.0357|+0.003053|+0.2143|0.529|yes|+0.000718|
|Y|[111](../configs/practice/111.json)|Independent|+0.000261|+0.0625|+0.001814|+0.1875|0.891|yes|+0.000302|

Eight of 13 final errors of [106 on U](../runs/106/support-live.json) occurred at one launch in U05. Removing the link test in 108 nearly erased the average area advantage over the peer tape. The wider search in 114 gave a fast start. In [its missed cases](../runs/114/support-live.json), 17 of 18 pooled rows lacked experience below the missed reserve. Targeting the lowest observed reserve in 116 and 117 put the paid-step gap over the limit. No tolerance was changed. The [stronger disagreement cue](../runs/112/support-live.json) also left 23 errors.

Y selects **106** on its own measurements. Only that rule proceeds. The full [Y results](../runs/120/results.json) retain its two alternatives. A high rank or four positive means here cannot establish a stable gain. That requires a separate, locked R analysis.
