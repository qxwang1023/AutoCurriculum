# When should the teacher revisit a launch?

[Protocol](adapt-protocol.md) · [106 reference](practice-development.md) · [Registered teacher selection rule](../autocurriculum/adapt/selection.py)

A fixed profile first draws a bucket. Every teacher in this study uses the same probabilities, student, reward, annealing and total number of interactions. Only the task ID **within** the bucket can change. Every live instructor first draws the normal uniform proposal. A separate gate chooses whether to compare a sample of candidate IDs. Unknown IDs have no visible coordinates. An instructor only learns the launch from a completed flight.

The first version uses [106](../configs/practice/106.json) until 8,000 charged steps. It favors an uncredited row with a previously observed transition to a now-credited successor. Unseen tasks come next, followed by rows with the fewest logged coast attempts. After 8,000 steps 106 keeps the latter two priorities. Credits propagate only through steps actually recorded during training.

[1020](../configs/adapt/1020.json) asks whether **new evidence at the successor** should change which coast deserves another attempt. The teacher keeps its own numerical estimates using only the recorded actions, outcome, public update rule and visible states of completed flights. It replays each step once in order. A terminal return is +1 on success and −1 on failure. Otherwise the teacher uses 0.97 times its highest estimate at the visited successor. It moves the recorded action estimate 18% toward that target. These bookkeeping values are reconstructed from the log. There is no access to the student's table, alternate-action simulation, feasibility query, probe episode or extra training update.

Suppose the teacher's estimates favor a burn. A coast from this row was actually observed. With the most recent recorded successor, the coast's target now exceeds the best current estimate at this row. After the early period, 1020 prioritizes these rows by multiplying the comparison cost of **other** known rows by two. The cost before multiplication is still the number of coast attempts. An unseen ID keeps priority −1. The student is free to burn on a repeated launch and may arrive with a different reserve. A cue is evidence for a lesson, not a command or proof of feasibility.

The [independent audit](../autocurriculum/adapt/audit_residual.py) reconstructs the cue using separately recorded before-action states and a second implementation of the arithmetic. A [separate transcript check](../autocurriculum/adapt/transcript.py) accounts for student exploration, every legal action, terminal conditions and all 21 numerical Q checkpoints. Teacher timing includes the running evidence updates. Offline audit time is kept separate.

## Discovery on LD

Six partitions, eight students each. The same 48 training seeds and development lists are used for each change. Each entry is a new teacher and its own reciprocal control. The fixed comparator is common. AUC differences use a 0–1 scale, endpoint differences are percentage points. Error counts pool 17,040 student–launch pairs for diagnosis only. All seven rules passed both exposure gates. These are selection data.

|Run|Change from parent|Strict errors|Area above peer|End above peer|End above fixed|Rank score|
|---|---|---:|---:|---:|---:|---:|
|1020|106 with coast overtaking best, factor 2|7|0.002194|0.1429|0.2262|0.0015511|
|1021|1020 with factor 4|5|0.002576|0.1786|0.2500|0.0018800|
|1022|1020 with coast improving on itself|9|0.002445|0.1071|0.2024|0.0013050|
|1023|1020 with burn preference alone|3|0.002478|0.1667|0.2738|0.0017791|
|1024|1021 with burn preference alone|8|0.002063|0.0714|0.2143|0.0009761|
|1025|1021 with factor 8|8|0.002422|0.1429|0.1786|0.0015482|
|1026|1021 with switch at 4,000|9|0.002432|0.1786|0.2024|0.0017295|

The highest endpoint belongs to 1023. The two have equal worst-two mean endpoint differences against their respective peers. A larger peer advantage on both area and endpoint puts 1021 first. After the last three variants failed to improve the leading score, the [shortlist](../runs/1041/shortlist.json) closed at 1021, 1023 and 1026. The [LT roster](../runs/1041/manifest.json) includes the original 106, its peer and the fixed comparator. Validation starts again on eight different partitions. Each candidate keeps its own controls.

For a concrete change use `python tools/adapt_lesson.py 1021`. The first paired LD training histories agree for 1,249 lessons. At paid step 8,057 the teacher selects ID 43 in place of ID 61. The repeated flight crashes. A favorable log signal does not guarantee immediate success. The example is a training event and has no role in scoring.

## Fresh ranking on LT

All three candidates passed both practice gates. Each row covers eight fresh partitions with eight students each, under the same 089 fuel rule. The [choice](../runs/1041/choice.json) uses exact fractions. Counts and rates refer to development probes. The [full results](../runs/1041/results.json) include all nine conditions.

|Teacher|Area|End %|Strict errors|Area above peer|End above peer in points|End above fixed in points|Rank score|
|---|---:|---:|---:|---:|---:|---:|---:|
|1021|0.962742|99.8214|20|0.000603|0.1071|0.1696|0.0006808|
|1023|0.962873|99.8661|15|0.000918|0.1786|0.2143|0.0013826|
|1026|0.962969|99.7679|26|0.000413|0.1339|0.1161|0.0008204|

Teacher 1023 wins this selection. Its 15 misses compare with 35 for its reciprocal control, 39 for fixed and 21 for 106. All 15 involved uniquely preferring a burn while a coast still permitted landing. The largest full-run paid bucket gap from the fixed profile was 0.8596 percentage points. Teacher 1026 had the highest area but the weakest endpoint. The gain in area over the peer shrank from LD to LT for all three candidates.

The [selected rule](../configs/adapt/1023.json) retains 106 for all lessons starting before step 8,000. Later, after a bucket draw and the 55% gate, sample eight IDs without replacement. An unseen ID has cost −1. For a known ID, if the largest current estimate strictly exceeds the coast estimate, use its count of observed coasts as the cost. Otherwise use twice that count. Take the first minimum. A known launch with no coasts can still win in either case. In this ablation the current preferred action suffices. The teacher no longer requires a recorded successor that makes coasting look better. On LT, 190,137 draws carried this preference cue. A cue does not imply a changed selection, let alone a correct one.

Use `python tools/adapt_validation.py LT` to inspect the training cues and the endpoint counts for all nine conditions. The LT ranking fixes 1023 for the [independent LH comparison](../runs/1042/config.json), including with map 1011. All inferential claims about feedback are reserved for LH.
