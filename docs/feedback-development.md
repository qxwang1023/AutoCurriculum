# What the development probes changed

[Study design](feedback-protocol.md) · [Roster](../runs/044/manifest.json) · [Fuel panel](../runs/060/choice.json)

All values in this note come from development probes. The E phase reuses 30 students' exploration seeds per method across five partitions. F uses 24 different seeds and four new partitions. The E and F numbers cannot establish a confirmation claim.

## A check before any larger run

[045](../runs/045/recovery.json) used two students per arm with 4,000 steps each. The process exited with code 73 after saving the second training blob but before issuing its receipt. Restarting reused the first receipt and recomputed eleven jobs. All twelve blobs were byte-identical to an uninterrupted control, including swapped peer assignments and every Q digest. The clock, 031 and four older baseline policies also reproduce the earlier engine's histories and Q tables when given the same streams.

## Sharing fuel experience

The 013 partial representation uses separate entries for zero, one and two units, then groups 3–5, 6–8 and 9 or more. Under the time-only profile, the [baseline](../runs/046/development.json) missed 85 of the 10,650 E endpoint flights. On 63 flights a unique highest-valued action made a soft landing impossible. Of these, 26 first occurred with six fuel units and 15 with seven. All 22 missing or tied decisions occurred at eight. These counts refer to the state at the mistake, which can be later than launch.

|Run|Change in fuel mapping|Area|Final %|Unique errors|Ties|Missing|
|---|---|---:|---:|---:|---:|---:|
|046|013 partial|0.93817|98.39|63|8|14|
|[047](../configs/feedback/047.json)|Isolate six|0.91382|96.59|166|14|13|
|[048](../configs/feedback/048.json)|Share from six|0.95253|98.99|53|0|0|
|[049](../configs/feedback/049.json)|Share from three|0.94139|98.15|107|0|0|
|[050](../configs/feedback/050.json)|Shift the cut with velocity|0.93926|97.97|92|5|10|
|[051](../configs/feedback/051.json)|Share from seven|0.94280|98.10|100|0|0|
|[052](../configs/feedback/052.json)|Cut by height with scale two|0.94620|97.78|118|0|0|
|[053](../configs/feedback/053.json)|Raise height scale to three|0.95003|97.81|115|0|0|
|[054](../configs/feedback/054.json)|Include squared velocity|0.95192|98.40|84|0|0|
|[055](../configs/feedback/055.json)|Require additional reserve on fast descent|0.94374|98.57|72|3|0|
|[056](../configs/feedback/056.json)|Share from five|0.95214|98.95|55|0|0|

Area and final success are equal-bucket means. Counts weight individual flights equally. After three unsuccessful alternatives to 048, we returned to the training histories. At the original 85 failed decision states, [048](../runs/048/against-046.json) increased median training visits to the encoded row from 60 to 124. It recovered 64 original failures and turned 32 previous successes into misses. [047](../runs/047/against-046.json) reduced median support to 42 and introduced 140 new misses. These are paired descriptive counts. Changing the grouping can also change the visited states. The height and motion alternatives used visible coordinates alone. A second [paired diagnostic](../runs/054/against-048.json) found 37 recoveries and 68 new misses under the motion threshold.

The [ranking](../runs/060/decision.json) was frozen before F training. On the [independent selection panel](../runs/060/development.json), 048 again led the prespecified score. It reached 99.15% with 36 unique errors, compared with 98.65% and 51 under the old mapping. 056 reached 99.07% with 39. 054 had the largest area of the three but ended at 97.97% with 86 unique errors. All subsequent personalized experiments use **048**, with fuel boundaries at 1, 2, 3 and 6.

To reproduce a support check using the saved histories, run `python tools/feedback_diagnose.py 048`. The command only accepts E runs. To recompute the F decision, run `python run.py feedback choose --run 060`.
