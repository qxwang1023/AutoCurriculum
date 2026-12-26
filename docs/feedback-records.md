# Personalized practice records

[Viewer](../report/feedback.html?lang=en) · [Registration](feedback-protocol.md) · [Development](feedback-development.md) · [Results](../report/feedback.json) · [Protocol inputs](../runs/044/manifest.json)

## Look at a decision

At the final checkpoint of [this flight](../report/feedback.html?lang=en&example=gain), the left student with seed 743690193 takes thrusts 1 0 0 0 2 2 2 from height 16, speed −1 and fuel 7. The peer-schedule student first differs at step 4. The side panel shows a different training launch chosen at step 39,998. Its encoded row had 111 previous visits, the fewest of the eight sampled rows. Select B to inspect the donor. Use [the reverse example](../report/feedback.html?lang=en&example=miss) to see the live teacher fail. The example picker favors opposite outcomes and readable flights. All starts contribute to statistics.

The two sliders have different units. The one under the vehicles moves through the logged thrust sequence. The lower one changes the trained policy and the preceding lesson, holding the launch and paired seed fixed. The initial checkpoint has no training decision. Select a partition bar, then a seed, to inspect a differing flight. In the mistakes section a jump selects the exact recorded action at which a soft landing became impossible. The offline recoverability check uses fuel and time remaining. Q values at that point were measured after training. They were never passed to the teacher.

## Read the evidence

- [Students](../report/feedback_students.csv) includes one row per run. A paired seed identifies one student in each of the seven methods. Students in adjacent pairs share their teacher streams but have separate exploration streams. The 24 partitions are the sampling units. Each partition contains 1,072 training, 355 development and 355 held-out initial conditions. Different partitions reuse the same finite world.
- [Timeline](../report/feedback_timeline.csv) has 21 rows per student. Checkpoint success uses equal weights for the five buckets. Practice since the previous checkpoint counts starts at their launch step and splits actual steps across windows. [Means](../report/feedback_means.csv), [pairs](../report/feedback_pairs.csv) and [intervals](../report/feedback_intervals.csv) distinguish partition means, student differences and full-sample estimates. For strict errors the primary difference reverses the sign of the strict column of the clock-minus-legacy student pairs.
- [Shares](../report/feedback_shares.csv) and [peer schedules](../report/feedback_peers.csv) cover all 20 windows and all 192 transfers. Each transfer preserves the exact prefix. The mean overlap was 99.107%, the minimum 96.015%. The 97% rule applies to the mean. Starts exhausted early in 88 recipients, with 24,102 steps in repeated tail lessons out of 7,680,000 recipient steps. Another 104 recipients left part of their list unused. Flight length depends on the student. Conditioning on that length can bias comparisons.
- [Errors](../report/feedback_errors.csv) gives the first irreversible action, possible alternatives and raw Q row. A missing row has blank Q fields. Bucket numbers start at one. The within-bucket index and global task offset start at zero. The global offset uses bucket order. [Origins](../report/feedback_origins.csv) gives counts for each distinct held-out start, including starts on which everyone succeeds. Starts may have different numbers of observations. [Development](../report/feedback_development.csv) excludes all T scores.
- [Flights](../report/feedback_flights.json) stores the 10,019,520 held-out action paths. Each partition is one Base64 stream containing zlib-compressed JSON. A dot separates successive paths in bucket order. An additional 415 high-altitude starts per student are represented only by their final outcomes in the original sealed files. Use a browser with DecompressionStream support. The Python readers have no third-party dependencies.

## Rebuild without training

Run from the project root with CPython 3.11 or newer. Archival generation used CPython 3.14.6. Commands operate offline. The time limit applies per invocation. All routines use one numerical thread. They check for the root stop file between students. Resume an interrupted operation by repeating it, with `--resume` on training. A pause is not a complete roster. Do not remove a stop file left by another operator.

```sh
python run.py feedback report --minutes 15
python tools/verify_feedback.py --minutes 10
python tools/sync_feedback.py
python run.py feedback explain --job T01-743690193-live --step 40000
python run.py feedback export --job T01-743690193-live --file exports/lesson-081.json
python run.py feedback replay --file exports/lesson-081.json
```

The [training lock](../runs/081/lock.json) binds the roster, configuration, decision, source checks and independent [audit](../runs/081/audit.json). The [score index](../runs/081/scores.json) binds every compressed result to that lock. The report builder reads those results directly. The verifier regenerates partitions with a fuel-constrained Boolean search, checks the binary lesson keys, computes landing outcomes from the saved actions and uses integer-weighted counts for the six bootstrap intervals. It never calls a student policy. Optional UI checks use an already installed Playwright and Chrome or Edge via `node tools/check_feedback.js` and `node tools/check_feedback.js --edge`.

## Independent regeneration

Use an empty checkout of the corresponding source snapshot in a separate directory. Retain [042 configuration](../runs/042/config.json) in place at its relative path and use the registered configuration files. Keep the published archive intact. For archival reproduction use the same interpreter version. An independent run has new receipt times and its own lock. Compare trajectories and scientific results, not wall times. The command below uses 046 as an example.

```sh
python tools/feedback_assign.py
python run.py feedback train --run 046 --resume --minutes 20
python run.py feedback summarize --run 046
```

1. The optional 045 pilot uses two different seeds. Reproduce 046 through 056 in order as above. All candidate files are under [configs](../configs/feedback/).
2. Run `python run.py feedback prepare --run 060`, then train and summarize 060 and run `python run.py feedback choose --run 060`. Repeat training and summarization for each run from 061 through 076. Reproduce the G panel by substituting 080 in the preparation, training, summarization and choice commands.
3. Use the following order for confirmation. Commit the training lock before scoring. Repeating a score command validates completed entries. A missing entry after publication is an error. Restore damaged files from an intact archive.

```sh
python run.py feedback prepare --run 081
python run.py feedback train --run 081 --minutes 20 --resume
python run.py feedback audit --run 081 --minutes 20
python run.py feedback lock --run 081
python run.py feedback score --run 081 --minutes 20
python run.py feedback report --minutes 15
```

The 068 teacher gave a mean of 888 distinct launches to each student and the time profile gave 1,041. Both aggregate practice checks passed. These checks constrain proportions, not the identity of all assigned conditions or the distribution of states reached mid-flight. The most frequent live miss was height 15, speed −4 and fuel 8, with 37 misses in 40 paired attempts. Its repeated appearances do not represent 40 independent partition draws.
