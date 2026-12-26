# Following a result back to the records

[Experiment design](adapt-protocol.md) · [Development and reproduction](adapt-records.md) · [Supplementary design](window-protocol.md) · [Timing](adapt-cost.md)

## What can be compared

|Question|Difference|Held constant|What else can vary|
|---|---|---|---|
|Does a live teacher beat the fixed profile?|live − clock|089, bucket profile, step budget|Which starts are chosen inside a bucket and the resulting flight lengths|
|Does the student's own feedback help?|live − peer|089, pooled scheduled IDs before clipping, step budget|Who generated the order, paid timing of draws and the tail|
|Is the late priority useful relative to 106?|live − bridge|089, early rule and bucket probabilities|Late selection and everything downstream|
|Does a new fuel boundary reduce explicit errors?|clock − cut for strict error, cut − clock for landing|Fixed bucket profile, learning rule and step budget|Which fuel levels share a row, table updates and later actions|
|Does personal feedback work with the new map?|joint − shadow and joint − cut|1011 and the step budget|Same caveats as the first two rows|
|Does personal feedback still contribute after the opening?|live − late in W|Every command, value update and draw through the switch|The source of the later tape, later actions and exposure to the tail|

In each pair the student uses the same exploration seed. A partner has a different exploration seed. The teacher's proposal and bucket streams are coupled within a dyad. Student parameters always start afresh. Changing a flight changes when the next lesson begins. A fixed profile fixes probabilities as a function of paid time. It does not force both students to spend exactly the same time in a bucket. The exposure checks measure this difference.

## From one launch to a conclusion

1. Pick a split and seed from the [assignment index](../runs/1000/manifest.json), then find the adjacent two-seed key in the [training enrollment](../runs/1042/manifest.json). The order of the two seeds matters.
2. A key identifies a compressed training record in `runs/1042/batches`, a receipt in `receipts` and an observation in `sealed`. The [training lock](../runs/1042/lock.json) covers every receipt, each receipt covers the compressed training bytes, and the score inventory binds the sealed bytes to that lock. Reloading an observation never calls the training engine.
3. Read the method and seed in the observation's `results`. Each `curve` entry contains five binary strings, one per bucket. The within-bucket index in `sealed.json` selects the corresponding flag. The fifth bucket has 35 starts. The viewer and its query parameter `task` number them 1 through 35. Stored array indices and the exported `index_zero_based` start at zero. Training IDs live in a different list.
4. A student rate averages the five within-bucket proportions. One landing in B5 therefore changes a student's endpoint by (1 / 175). Across 1,152 students the same change contributes (1 / 201,600). A difference in the absolute number of failures across **different** buckets need not equal the macro-rate difference times any single denominator.
5. Integrate the 21 points using the trapezoidal rule divided by 40,000. Equivalently, add the first and last rates to twice the sum of the interior rates and divide by 40. Use the same calculation over the shorter window for the W post-switch area, dividing by 32.
6. Compute student differences on the same split and seed, retain exact fractions for signs and average 32 differences per split in LH or 16 in W. Bootstrap entire partitions. The 36 partition differences supply the variability for each interval. A launch repeated across seeds is never treated as additional independent evidence. The separate checks ask how much conclusions depend on a particular launch or partition.

## Empty error counts

A student with no errors of a particular type has an empty sum. Python returns the integer zero for this sum. The first report attempt stopped at the frozen requirement for exact fractions in every pair. The [input adapter](../autocurriculum/adapt/rational.py) checks that the classified error count really is zero and passes an exact 0/1 to the unchanged analysis. It rejects floating-point inputs, nonzero integers, and inconsistent counts. No observation was removed or rescored. This applied to 5,888 empty strict sums, 8,021 empty tied sums and 8,063 empty unvisited sums across the seven arms. The [regression checks](../tests/test_adapt_zeros.py) include two perfect controls and a rejected rounded zero.

## Which decision matters?

A flight can start with a uniquely favored coast, yet lose the last feasible landing several moves later. Four different summaries answer different questions.

- A **strict error** concerns only the first move that removes all feasible continuations. The winning set of legal actions according to the student's table has exactly one element, the action that was taken. A strict avoidable burn is a strict error where that action costs fuel and a coast was feasible. Feasibility is checked after training using only the remaining steps.
- **Unique first choice plus landing** counts a soft landing only if the launch row had one highest-scoring legal action. All original starts remain in the denominator. A uniquely legal action at zero fuel carries little information about learning, even if the visited row has a unique maximizer.
- **Unique B5 path plus landing** asks the stricter question on every step, including late braking. This measure is limited to B5, where complete command sequences for successful and unsuccessful flights are available. For other buckets a single success flag cannot reconstruct that path.
- **First different move** uses B5 endpoint pairs in which exactly one flight lands. The two flights received the same initial condition, so before their first different action they must have identical physical states. The winner's mask there shows whether the winner followed a unique estimate, a tie or a default. The losing student's first irreversible move can occur then or later. Restricting attention to opposite outcomes is descriptive. It does not identify the effect of forcing just one action.

The viewer groups outcomes under *Action choices and fuel*. Open the launch table to examine all attempts from a particular height, velocity and fuel triple. The [launch census](../report/adapt_launches.csv) sums up the first action and its supporting mask, separately for each condition. The three kinds of successful first move partition the landings. The count of completely unambiguous successes is a subset. The last three fields count all first thrusts, even on a failed flight. These descriptive counts come from saved B5 data at step 40,000. They add no tests to the registered family.

Use the button below that table for the same launch, or open the last disclosure for the full B5 comparison. Choose the two arms, select the winning side and restrict the decision type. Replay goes directly to the different move. The altitude display clips at the surface as the world does. A flight download also includes the signed height from the last arithmetic update in `raw_end_height`. No alternate trajectories are generated.

## Packet and policy formats

A training policy stores changes in the set of maximizing actions at each of 21 checkpoints for a row. Bits 0 through 2 indicate thrusts 0 through 2. A zero mask means there was no row. Among maximizers the lowest legal action wins. With no row the learner coasts. The decoder recomputes the fuel group from visible state and the registered map. A mask is an action preference, never a Q value or an optimality certificate.

The offline page embeds one deflated packet per split. Its axes are student, arm, checkpoint and B5 index. The last axis is a space-separated line of tokens. The first digit of a token is the initial mask and the second digit is the observed landing flag. The remaining digits before an optional slash are the commands in order. If the slash is present, the following digits give every subsequent mask. If absent, all subsequent commands were unique maximizers and each mask equals one shifted left by the recorded thrust. This convention is verified against the policies, including ties and absent rows.

Only the currently selected partition needs to be decompressed for custom starts. The browser keeps at most two decoded partitions. Named cases additionally have explicit copies for browsers without a native decoder. Download the numeric tables together or save the flight packets separately. All calculations and controls work from local files.

## Verification order

```sh
python run.py adapt report
python tools/verify_adapt.py --minutes 20
python tools/verify_atlas.py --minutes 20
python tools/verify_lh_tables.py --minutes 12
python tools/verify_courses.py
python tools/sync_adapt.py
```

The report reads the locked observations, reconstructs the tables, stages and hashes every export, then updates the standalone HTML last. For a layout-only change use `python run.py adapt render` on a consistent set of exports. The independent checks reconstruct arithmetic in integer units, compare the recorded moves with a separate decoder and reproduce training without a teacher. The table verifier reconstructs every student’s endpoint and attainment, all split means and standard deviations, and the exact sign count and mean when dropping each physical start wherever it appears. In the error export, the last two columns distinguish a burn when coasting remained feasible from the subset where that burn was the unique highest estimate. The documentation check verifies example coordinates and outcomes before comparing both README tables. A published report cannot be recreated from a partial panel.

## Supplementary exchange

```sh
python tools/window_pilot.py
python run.py window register
python run.py window prepare
python run.py window train --resume --minutes 25
python run.py window lock
python run.py window score --minutes 25
python run.py window summarize
python run.py adapt report
python tools/verify_window.py
```

The rehearsal uses existing LD assignments only. On a new run, register and commit the assignment and implementation before any W training, and commit the complete training lock before scoring. Each bounded command resumes only missing batches. No unfinished panel is summarized. A W score inventory adds separate tables to the LH viewer, leaving all LH observations and decisions in place. The last verifier recomputes ten intervals, checks exposure, checks each of the 105 exported method and time combinations and compares the early outcomes for every student. The W chart plots the pointwise success difference in percentage points. Its shaded opening covers the first 8,000 interactions. It does not infer a date at which an intervention becomes statistically distinguishable. The [timing study](adapt-cost.md) has a separate enrollment and no scoring step.
