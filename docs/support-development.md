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
