# Exploratory interference check

The registered intervention in [run 009](../runs/009/config.json) had no immediate B1 declines. Post-hoc inspection found zero intersections between the encoded rows used by pre-block B1 **development** rollouts and the rows updated in the B5 block across all 160 conditions. This limits what the negative result can tell us about forgetting.

This follow-up was designed **after** inspecting the registered outcomes. It only uses earlier development seeds, development probes and the two existing representations from runs 003 and 006. No new held-out scores are computed. It cannot change the primary comparison.

## Prediction

When the fuel encoder groups every state with fuel ≥2, the B5 update set should intersect the pre-block B1 path in more of the 32 matched students than under the seven-bin representation. The number of students with an immediate B1 decline should also be larger. A shared row is an opportunity for interference. It need not change the greedy action.

## Design

Run the same 256-lesson B5 block at step 20,000, with the same exploration clock and total budget as in the registered intervention. Use eight development seeds and the four core teachers. [Run 011](../configs/stress-width.json) uses the original width-three table. [Run 012](../configs/stress-legal.json) changes only the fuel encoding to legal-action groups. Verify every pre-block table against the already recorded regular run for its representation. Verify the same ordered forced starts within each training seed and across both representations. Count unique encoded row intersections on development probes, B1 success before and after, the number of declines, the gap after 6,000 steps, and recovery confirmations. For paired intervals average each seed across the four curricula before resampling the eight seed differences.
