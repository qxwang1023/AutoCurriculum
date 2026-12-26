# Exploratory interference check

The registered intervention in [run 009](../runs/009/config.json) had no immediate B1 declines. Post-hoc inspection found zero intersections between the encoded rows used by pre-block B1 **development** rollouts and the rows updated in the B5 block across all 160 conditions. This limits what the negative result can tell us about forgetting.

This follow-up was designed **after** inspecting the registered outcomes. It only uses earlier development seeds, development probes and the two existing representations from runs 003 and 006. No new held-out scores are computed. It cannot change the primary comparison.

## Prediction

When the fuel encoder groups every state with fuel ≥2, the B5 update set should intersect the pre-block B1 path in more of the 32 matched students than under the seven-bin representation. The number of students with an immediate B1 decline should also be larger. A shared row is an opportunity for interference. It need not change the greedy action.

## Design

Run the same 256-lesson B5 block at step 20,000, with the same exploration clock and total budget as in the registered intervention. Use eight development seeds and the four core teachers. [Run 011](../configs/stress-width.json) uses the original width-three table. [Run 012](../configs/stress-legal.json) changes only the fuel encoding to legal-action groups. Verify every pre-block table against the already recorded regular run for its representation. Verify the same ordered forced starts within each training seed and across both representations. Count unique encoded row intersections on development probes, B1 success before and after, the number of declines, the gap after 6,000 steps, and recovery confirmations. For paired intervals average each seed across the four curricula before resampling the eight seed differences.

## Observations

The [paired record](../runs/012/comparison.json) contains every student. Rebuild it with `python tools/stress.py`. Both predictions held on these development probes. The extra mean drop under strong sharing was 7.77 percentage points with a paired interval of [4.91, 10.46]. The gap after 6,000 further steps was much smaller and its interval crossed zero.

|Fuel grouping|Any shared row|Immediate B1 decline|Mean B1 before|Mean B1 after|Recovery confirmed|Restricted mean steps|
|---|---:|---:|---:|---:|---:|---:|
|Width three|0/32|0/32|99.82%|99.82%|32/32|500|
|Legal actions|32/32|23/32|99.36%|91.59%|28/32|3,703|

For the fixed curriculum at seed 47, the legal-action table fell from 107/107 to 70/107. It briefly returned to 107/107 at 3,500 steps. The next check fell to 89/107, so it never confirmed recovery within 6,000 steps. Three more unconfirmed cases were fixed at seed 11 and progress at seeds 101 and 131. Fixed at seed 11 showed no immediate drop but fell later. The two-check rule counts all four.

The block starts were identical, and all 64 pre-block tables matched their corresponding no-block runs. The comparison changes both how experience is shared and the policy learned before the block. Intersection alone does not prove a causal mechanism. This high-sharing stress condition differs from the **partial** fuel sharing in run 010.
