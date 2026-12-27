# Two forced paths as an independent check of SC

This diagnostic was planned after the original endpoint and control counts were known. Its time course is **post hoc**, separate from the SH learning curves. Use both original arms of the fixed 1127 comparison in SC01–SC16, all six existing students per split, the same two launches and all 21 existing checkpoints. Count both failures and ties in every denominator. No new students, questions or rules are introduced. There is no selection or testing based on an early frame.

## A proof with no policy lookup

At a safe touchdown from a positive integer height, terminal velocity has to be −1 and height has to be zero. At either specified start velocity is −4. To land in T decisions the sum of the thrusts must be T + 3. Fuel is eight so T ≤ 5. Increasing velocity by three takes at least three decisions. With three decisions, maximum braking at every step only descends six units. With four, there are seven units of thrust to allocate, so the fastest safe descent possible places a thrust of 1 first and three thrusts of 2 thereafter. This descends ten units. Neither duration is sufficient.

At T = 5, five thrusts of 2 would descend five units in total. Exactly two units of thrust must be removed to finish at speed −1. Removing a unit on the first step adds five units to the descent. The five possible multipliers are 5, 4, 3, 2 and 1. For height 14 the only way to add nine is 5 + 4. For height 15 the only way to add ten is 5 + 5. Both implied paths respect every physical constraint and end with zero fuel.

|Decision|State from 14|Required thrust|State from 15|Required thrust|
|---:|---|---:|---|---:|
|1|(14, −4, 8)|1|(15, −4, 8)|0|
|2|(10, −4, 7)|1|(10, −5, 8)|2|
|3|(6, −4, 6)|2|(6, −4, 6)|2|
|4|(3, −3, 4)|2|(3, −3, 4)|2|
|5|(1, −2, 2)|2|(1, −2, 2)|2|

The first two decisions depend on different states. Decisions three to five use the very same physical state, remaining time and policy for a given member. A single wrong action along either required path immediately rules out a safe landing.

## Reading the original rows

An independent reader decodes the original two students in each archive. On a forced state it obtains the original legal maximizing set, or all legal actions only for a verified missing row. The required thrust must be present, and it must precede every competing action in the applicable priority list. The first failure of this constraint gives the first irreversible tick. Record the reason at that tick, separately distinguishing a strict row, a tie that excludes the required choice, a tie broken against it and a missing row. Keep physically possible actions out of the student's actual selection process.

Use the original six priorities under the three established scopes for each whole flight. Count the single questions, the number of students who land twice and the number landing twice with both initial actions uniquely preferred. Track the role of the first mask among successes. The one-step control is restricted to the height-15 launch at the original endpoint, with thrust 1 only when that first row is absent.

For fresh independent choices, multiply the reciprocal number of eligible actions along the required path. If any required thrust is unavailable its probability is zero. For the same student's double landing, multiply the two launch probabilities, because independent streams are assumed. The suffix from decision three must therefore be traversed successfully twice. Under the whole-comparison lottery use one priority on both launches and average the joint indicator over the six priorities. Never multiply the two whole-order means to stand in for this joint probability.

At training step zero all required rows are absent. Each required choice is one of three legal thrusts. Both individual probabilities under independent choices are 1/243, and the independent double probability is 1/59,049. With a single priority the first thrust and later full thrusts cannot both be selected along either path. Every deterministic indicator is zero. This is a hand calculation at an existing checkpoint.

## Verification

Check the hand calculation and every forward prediction against full dynamic replay from the actual launch with an independently decoded input. Compare all original flags, first-loss ticks, trajectory outcomes, exact stepwise values and deterministic same-student intersections. Verify all endpoint results against both sealed stages and the single-step control against the audit stage. Report the common-order table at all 21 checkpoints with all exact values available in `python tools/orders_pressure.py --detail`. First time the same SC01 dyad with `--pilot`. The CPU, one-batch guard, memory ceiling, archive integrity, prescribed deadline and original stop conditions still apply. No extra raw history is written.

## Observations from the complete check

The SC01 pilot served only to measure cost. The full pass read the original 16 partitions afresh, covering 4,032 member-checkpoint combinations, 129,024 deterministic flights and 8,064 individual stepwise probabilities. Every constraint-based prediction agreed with the flight loop, including the first loss of feasibility. Here are selected checkpoints, with all rows available through the preceding command. Each six-tuple counts double landings in the original order of the columns 012, 021, 102, 120, 201, 210. The final two columns are probabilities for one uniformly selected SC student to succeed twice under the stated lotteries.

|Steps|Map|Double successes out of 96 by order|Fresh independent choices|One common priority|
|---:|---|---|---:|---:|
|0|both|0, 0, 0, 0, 0, 0|1/59049|0|
|2000|089|0, 0, 0, 0, 0, 0|883/69984|0|
|2000|1104|2, 2, 0, 0, 0, 0|833/31104|1/144|
|6000|089|3, 3, 3, 3, 3, 3|1/32|1/32|
|6000|1104|18, 18, 0, 0, 0, 0|401/5184|1/16|
|20000|089|8, 8, 8, 8, 8, 8|1/12|1/12|
|20000|1104|80, 80, 1, 1, 1, 1|41/144|41/144|
|38000|089|73, 73, 73, 73, 73, 73|73/96|73/96|
|38000|1104|95, 95, 1, 1, 1, 1|97/288|97/288|
|40000|089|74, 74, 74, 74, 74, 74|37/48|37/48|
|40000|1104|95, 95, 1, 1, 1, 1|97/288|97/288|

At the endpoint both maps land from 14 for all 96 students. Every one of those first choices uniquely prefers 1. From 15 on map 089, 74 unique coast decisions land. The other 22 unique decisions fail at once, with nine selecting 1 and thirteen selecting 2. On 1104, the first row is missing for 70, tied among all three for 24, uniquely coast for one, and tied between the two wrong actions for one. Under 012 the first three groups land. Under 102 the missing-only intervention retains 25, the tie-only intervention retains 71, and the joint intervention retains one. These three comparisons do not alter the one-launch control. The count of 25 coincides with the control because it is the first missing row that matters here. The stepwise result for 1104 equals `(1 + 94/3) / 96 = 97/288`. Equality of the two lotteries at the endpoint does not extend to the earlier frames.
