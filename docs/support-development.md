# Fuel sharing and feedback on new starts

[Questions and registration](support-protocol.md) · [Audit](support-records.md) · [Fuel ranking](../runs/1140/shortlist.json)

## Why two students can land for different reasons

A table row with no updates coasts. A tie involving the coast action also coasts. An empty row is enough to start successfully at height 15, velocity −4 and fuel 8 if the rest of the policy can brake. At height 14 in the same descent the student must retain enough evidence for thrust one. Either of those actions can be uniquely preferred due to experience at a different reserve. We measure landings, uniqueness of the first decision, and uniqueness throughout a B5 flight separately. They have the same denominator within their respective populations.

The development diagnostic [reconstructs individual histories](../tools/support_cues.py) from 1101. It checks the audit digest for all 48 students. The earlier teacher 1023 saw a shorter successful suffix starting with a coast at the **shared row** in all 18 cases where the height 15 launch was held out for development. The final policy chose a coast in just one. When that launch appeared in training, all 24 policies chose a coast. Neither statistic says the teacher knows the fastest feasible path.

## Fit using actual flights

[Training evidence](../runs/1101/clock.json.gz) comes from the completed SD fixed 089 flights only. For each state and each action it counts attempts, landings, students who tried it, students who landed after trying it, and the fewest remaining steps to a recorded landing. A shortest suffix of zero means there was no success. The table contains 6,978 states. A second, earlier input is [LD](../runs/1001/lock.json). Its counters cover reserves of four and above. The estimates are on-policy associations and include exploration.

The [fitter](../tools/support_maps.py) never reads an optimal action. The student's [mapping](../autocurriculum/feedback/fuel_neighbor.py) contains only reserve thresholds and links at equal height and speed. The [independent decoder](../autocurriculum/adapt/decode_neighbor.py) reconstructs each address separately. A level of zero or one is always represented exactly. All legal moves are the same within each remaining group. No logged length, action recommendation or score reaches the student.

## Development on SD

All fuel candidates used the fixed 089 lesson profile. Each used 48 students across eight splits, 40,000 interactions per student and no extra probes. End and firm are equally weighted bucket percentages. Each strict count is a first irreversible error with a unique maximizer. Counts use all 17,040 trials without bucket weighting. Lower ranks are retained.

|Rule|One change from the parent|Area|End %|Firm %|Strict|
|---|---|---:|---:|---:|---:|
|1102|Widen the lower band by one successful adjacent level|0.960228|99.5000|98.6947|42|
|1103|Link two or three to four on the same unique shortest recorded move and fewer than 24 winning students|0.962113|99.7500|99.1035|18|
|1104|Relax 1103 to fewer than 48 winning students|0.962823|99.7976|99.2857|15|
|1105|Isolate supported reserves where the next level adds successful full burns|0.955753|99.0351|98.5670|83|
|1106|Group adjacent levels where only the middle action won at the boundary|0.952659|98.9009|98.4724|75|
|1107|Keep only ascending links from 1104|0.961901|99.7619|99.2024|19|
|1108|Return high reserves to 089 while keeping the same borrowing rule|0.958546|99.4643|99.2738|45|
|1109|Return high reserves to 1009 while keeping the same borrowing rule|0.959718|99.4524|99.2857|46|

The 21 links in 1104 recovered many sparse low-altitude decisions but left a gap. All 16 successes in its 18 height 15 trials used either a tie or a default on the first action. The other two failed. Removing the 1011 coast-specific cutoffs in 1109 left firm success unchanged while strict errors rose from 15 to 46. At the other extreme, isolating many supported reserves in 1105 removed useful donors. The six trials at height 10, velocity −4 and fuel 7 all began with a tie or no row and failed. Three consecutive misses after 1104 led to the two cutoff ablations. None of these differences is a confirmation result.

```sh
python tools/support_evidence.py
python tools/support_maps.py 1102 1103 1104 1105 1106 1107 1108 1109
python tools/support_compare.py fuel
python run.py support shortlist 1140
python run.py support develop 1140 --resume --minutes 20
python run.py support select 1140
```

## Independent validation on SF

The [list](../runs/1140/shortlist.json) was fixed in commit `dd1745c` and then scored on eight fresh splits with 48 new student seeds per method. Higher composite rank determined the [choice](../runs/1140/choice.json) even when another method had more total landings.

|Map|Area|End %|Firm %|B5 path %|Strict|
|---|---:|---:|---:|---:|---:|
|089|0.959309|99.5119|99.0047|95.4167|41|
|1011|0.961885|99.8333|99.1078|95.8929|14|
|1104|0.960905|99.8214|99.3214|96.6071|15|
|1107|0.961326|99.7857|99.3095|96.5476|17|
|1103|0.961843|99.8333|99.1193|95.7143|14|

1104 led on the registered score, with a slightly lower end rate than 1011. Of 18 launches from height 14, eight succeeded on thrust one and ten started with an erroneous full burn. All 12 trials at height 15 landed. Ten started with no row and two with tied actions. The two-launch stress study measures the same student's performance at both heights. No validation example is a substitute for that study.

## What the live teacher can infer

A gate chooses between an independent within-bucket draw and a menu of anonymous, uniformly sampled indices. The original proposal stream advances on every draw. Indices become associated with a table row only when a student completes a flight from that index. One observed origin can share a row with others. The teacher's table receives the same sequential updates from those logged transitions. It never opens a student checkpoint, a candidate's unseen launch, a solver or an evaluation result. The reciprocal student receives the other student’s actual ordered lessons, with independent action noise. It provides no feedback to its donor.

For the first 8,000 steps, 1023 gives first priority to known rows lacking credit with a logged edge to a credited row. Unseen indices are next. Among the rest it favors low recorded coast counts. Credit spreads from a landing, one observed update at a time. From 8,000 onward, it scores known rows by the number of coasts, doubled if the largest estimate includes coasting. Costs are minimized with ties resolved by menu order. Unseen indices stay ahead of every known row.

[1120](../configs/support/1120.json) records a shortest observed successful suffix for each move at every shared row. Each time a lesson lands, all moves on its actual path can improve those records, even if an exploratory action occurred. When the estimated favorite has a longer record than another move, or has no successful record while another does, the row receives extra priority. Applying cost multiplier four to the other known rows implements this preference. An earlier successful landing can therefore cause a future lesson to be chosen without giving the student a hint about which move to take. A shorter path may also reflect a different reserve or a lucky sequence. It does not guarantee a better policy.

The [acting teacher](../autocurriculum/feedback/rule_duration.py) walks successful flights forwards. A [separate audit](../autocurriculum/adapt/audit_duration.py) walks them backwards from recorded transitions and rechecks every gate, menu, score and selected index. The original student, discount, learning rate, rewards, proposals and bucket profile remain fixed. The [diagnostic](../tools/support_teachers.py) shows which reasons occurred, realized overlap and the paired differences per split.

### Matched practice

The match applies to the full panel. In every comparison check both counts of lessons and charged interactions. A flight spanning windows contributes one lesson but can use paid time in two windows. For each measure, the mean across twenty window distances must be at most 3% total variation, and each bucket's overall share difference at most 1.5 percentage points. For a transferred course, the overlap fraction must average at least 97% and total variation in individual launch counts at most 3%. Replaying a tail is counted and disclosed. Reporting matched splits separately cannot replace the registered panel.

### Eight SD teacher trials

The two gain columns are personal feedback minus its recipient control, in percentage points. The charged gap is the largest absolute full-course bucket share difference from the fixed clock, in percentage points. More accurate landing alone does not guarantee a higher score. After the practice gates, the ranking uses the smaller weighted advantage against fixed and transferred practice, including the two least favorable development splits.

|Rule|Single change|Area|End %|Area gain × 100|End gain|Charged gap|
|---|---|---:|---:|---:|---:|---:|
|1120|Add fourfold priority for a shorter successful suffix|0.962375|99.7262|+0.21294|+0.10714|0.704|
|1121|Require the shorter record to start by coasting|0.961764|99.7262|+0.15896|+0.08333|0.743|
|1122|Expand 1120 to 24 late choices|0.963543|99.9762|+0.28753|+0.27381|1.474|
|1123|Reduce the late menu from 24 to 20|0.963115|99.9167|+0.29883|+0.25000|1.304|
|1124|Remove the general burn priority in 1122|0.963151|99.9643|+0.29706|+0.32143|0.981|
|1125|Remove the short suffix priority in 1122|0.961747|99.8333|+0.14449|+0.15476|1.410|
|1126|Remove the short suffix priority in 1124|0.961817|99.7619|+0.20362|+0.10714|1.130|
|1127|Expand the early choices of 1124 from 8 to 24|0.964816|99.9643|+0.36731|+0.23810|1.100|

At width 24 the first four practice windows and the five observations from zero through 8,000 were identical for all 48 paired students across 1122, 1124, 1125, 1126 and 1023. With the older preference for a burn, the suffix signal increased area on all eight development splits, and end success by 0.14286 percentage points on average. Without that preference, the suffix signal increased area on seven splits, and end success by 0.20238 percentage points on average. For either contrast five splits favored the suffix rule at the end, two tied and one declined. At height 15 there were 18 successes with the suffix signal in each setting, compared to seven and zero without it. The full [factorial check](support-checks.md) also counts the contribution of the older preference.

1122 had only two final errors, but its paid share difference from the fixed profile came close to the cap. Five of eight splits independently passed all fixed-profile checks for that teacher. Widening the early menu in 1127 raised the number of early reviews of credit links from 1,900 to 2,632. The [shortlist](../runs/1141/shortlist.json) is 1124, 1127 and 1122 in development order. The two weaker development splits still contribute to the ranking. No experimental filters were added after observing these results.

```sh
python tools/support_teachers.py 1101 1122 1124 1125 1126 1127
python tools/support_ablation.py
python tools/support_compare.py teacher
python run.py support shortlist 1141
python run.py support develop 1141 --resume --minutes 28
python run.py support select 1141
```

### Independent validation on ST

The [choice record](../runs/1141/choice.json) ranks 1127 first on eight fresh validation splits. The transfer checks passed for every challenger. **All three missed the 1.5 percentage point full-course paid-share limit against the fixed clock.** The ranking function places adequate candidates first and then sorts by the smaller of the two comparison scores. When all fail, the best-ranked challenger is still evaluated exactly as registered. The lack of an adequate fixed match prevents a matched-practice claim on ST. The independent SH checks retain their original thresholds.

|Method|Area|End %|Firm %|Strict|Largest step gap to fixed in pp|
|---|---:|---:|---:|---:|---:|
|Fixed clock|0.956413|99.4881|99.0611|43|0|
|1023|0.961043|99.7738|99.3466|19|1.2453|
|1023 transfer|0.959589|99.6548|99.2159|29|1.3167|
|1124|0.961883|99.8095|99.3985|16|1.5883|
|1124 transfer|0.960308|99.6786|99.2594|27|1.6323|
|1127|0.963331|99.8810|99.4423|10|1.5454|
|1122|0.962371|99.8333|99.4104|14|2.0235|
|1127 transfer|0.959952|99.5714|99.1009|36|1.6328|
|1122 transfer|0.960477|99.6190|99.1604|32|2.1109|

Each row has 48 students. The [configuration](../runs/1141/config.json) defines all nine arms. For 1127 the average overlap with the other student's ordered lessons was 99.116%. Of 48 paired endpoint differences from transfer, 19 were positive, two negative and 27 tied. The height 15 case fell from 18 successes out of 18 in SD to three out of twelve in ST. The height 14 case did not occur in the ST development list. This variability is why a separate simultaneous two-launch stress test was registered in advance.
