# Why the quickest soft landing uses the least fuel

[中文](altitude-duration.zh-CN.md) · [Executable checks](../tools/altitude_duration.py) · [Practice reachability](altitude-support.md) · [Registered decision](altitude-protocol.md)

This exploratory calculation preceded the high-altitude index and uses only the integer dynamics. It leaves the registered rules and thresholds unchanged. Only diagnostic code examines completed flights. The student, teacher and primary scorer have no access to this calculation.

## Decisions that share one row

At height 24 and velocity −4, reserves 10 and 11 share a row under map 089. Whether each thrust preserves the opportunity for a soft landing depends on both fuel and time. Remaining ticks include the current action.

|Fuel|Ticks|Thrusts preserving an opportunity|If the student applies 2|
|---:|---:|---|---|
|10|24|0, 1|Short by one fuel unit|
|11|24|0, 1, 2|A soft landing is still feasible|
|11|7|0, 1|Short by one tick|
|10|7|0, 1|Short by one tick and one fuel unit|

Thrust 2 takes the vehicle to height 21 at velocity −3. From there a soft landing needs at least seven more ticks and nine more units of fuel. This row hides a difference in the available margin. All four cases still have choices in common.

## From velocity to feasibility

Starting at a positive integer height, ground contact requires negative speed. Soft contact requires a speed no lower than −1. Thus every soft landing ends at −1 from height one. Let the current state be $(h,v,f)$. If a successful flight takes $t$ more steps, summing $v_{i+1}=v_i+a_i-1$ gives

$$
\sum_i a_i=t-v-1 .
$$

At a fixed initial speed, every extra tick costs one more unit of fuel. All costs are nonnegative, so covering the total also covers each prefix. Let $d(h,v)$ be the shortest soft landing time with the ceiling at 40 and with unlimited time and fuel. Use infinity if there is no path. Given $L$ ticks left, a soft landing is possible exactly when

$$
d(h,v)\le B,\qquad B=\min(L,f+v+1).
$$

Reverse search from $(0,-1)$ through all nonterminal predecessors gives $d$. Each legal action reduces both $L$ and $f+v+1$ by one. If the next state is airborne and has shortest duration $d'$, available slack $B-d$ shrinks by $1+d'-d$. The decrement is nonnegative since taking this step followed by a quickest completion is itself a candidate path.

**When is it too late?** The first action that consumes more than the remaining slack loses the opportunity. For a finite continuation compare $d'$ with remaining ticks and $d'-v'-1$ with remaining fuel. Distinguish time alone, fuel alone and both. Separate immediate crashes and escapes from subsequent states where braking or slowing the ascent is physically impossible even with unlimited time and fuel. The actual policy continues to the end in every case.

## When even unlimited fuel cannot help

Put $D=|v|(|v|-1)/2$. At negative speed, maximum thrust increases velocity by at most one per tick. The least descent through recovery to speed −1 is $D$. If $h<D$, hard impact is unavoidable. At $h\ge D$, the vehicle can hold speed −1 once recovered and reach a soft landing. At positive speed, applying zero until speed reaches zero gives the smallest climb, also $D$. The necessary and sufficient condition is $h+D\le40$. The vehicle can then descend steadily at −1. At zero velocity all legal heights admit a path.

Exactly 528 height and velocity pairs at heights 1 to 40 meet these geometric conditions. Their velocities lie between −9 and +9. The longest minimum duration is 21. Reverse enumeration and the inequalities agree throughout. This relaxation serves only to distinguish the physical constraints.

## Does sharing a policy row force incompatible decisions?

Every fastest path from the same height and velocity costs the same minimum fuel. Its first action is legal and preserves a soft continuation at **every feasible combination** of remaining fuel and time. Even without a fuel distinction, all feasible queries at that height and velocity share a feasible action. The shortest remaining duration decreases by one on a shortest path, so this argument applies at every subsequent step. This existence result says nothing about which actions a learner acquired. It supplies no extra rule for empty rows or ties.

The audit enumerates 1,536,000 queries with heights 1–40, speeds −32 through 31, fuel 0–24 and 1–24 remaining steps. Of these, 131,585 are feasible, occupying 694 rows under map 089. In 411 rows the viable action sets differ between feasible queries. Every one of the 694 rows has a nonempty intersection. Feasibility and action sets agree with finite-fuel search, and the fuel costs agree with the original recursion.

## Earliest possible loss

For each feasible high launch, enumerate legal commands to find the earliest time **some action sequence** can lose the opportunity. An actual policy can lose at that time or later, or retain the opportunity throughout.

|Bucket|Tick 1|Tick 2|Tick 3|Tick 4|Tick 5|Starts|
|---|---:|---:|---:|---:|---:|---:|
|B1|0|4|11|28|15|58|
|B2|0|20|25|59|16|120|
|B3|0|18|52|26|0|96|
|B4|2|48|22|0|0|72|
|B5|36|12|0|0|0|48|
|Total|38|102|110|113|31|394|

Only 38 launches allow an irreversible first action. Equal bucket weights give a ceiling of $(2/72+36/48)/5=7/45$, about 15.555556%. All three first actions are viable for 356 launches. Among the others, 22 allow 0 or 1 and 16 require 0. The registered fuel-margin buckets remain unchanged.

From feasible high starts there are 88,680 distinct legal edges on still-feasible prefixes, deduplicated by state, remaining time and action. Of these, 18,579 lose the opportunity. These counts do not weight edges by actual student visits. The observed results use 60/k units per failing priority. A complementary timing table finds the earliest loss across orders at each position. If several orders tie for earliest loss, it divides the 60 units equally among those orders only. Both methods retain the full denominator.

~~~powershell
python -S -B tools/altitude_duration.py --boundaries
python -S -B -m unittest discover -s tests -p test_altitude_duration.py
~~~
