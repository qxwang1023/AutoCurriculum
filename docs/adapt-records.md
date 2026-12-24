# Reproducing the four-digit studies

[Design](adapt-protocol.md) · [Registered configurations](../configs/adapt.json) · [Assignment index](../runs/1000/manifest.json) · [Interrupted write](../runs/1001/recovery.json)

Only the Python standard library is needed. Run commands in the project directory. Keep the historical records in place. The profile, reference arms and their training lock come from [123](../runs/123/config.json). The new assignment checks for seed or complete-list reuse against 044, 082 and 122. A clean checkout includes all saved data. Leave existing run directories alone. Each operation compares existing bytes and refuses a changed or missing sealed observation.

```sh
python run.py adapt register
python run.py adapt prepare 1001
python run.py adapt replay 1001 --batch LD01-3537790103-3770840601
python run.py adapt summarize 1001
python tools/adapt_support.py --inspect
python tools/adapt_diagnose.py 1001 clock
```

**What a replay tests.** The first LD batch comprises two student seeds, each under the fixed profile, teacher 106 and a reciprocal exchange of the two live tapes. The pilot was stopped by a real process exit after writing the compressed payload, before writing the receipt. Resuming the batch preserved its original bytes and modification timestamp. A separate uninterrupted replay agreed on all six individual histories, 240,000 charged actions, greedy policies and hashes. No pilot student was removed.

Each batch file stores student identifiers, all 21 checkpoints of maximizing legal action sets, training counts, the number of completed flights, exploration totals and hashes for replay. Tables of numerical Q values are regenerated during replay. The audit separately follows each recorded launch, reconstructs training random draws and the learner updates in order, and compares all full-precision checkpoint hashes. Recorded costs include training and the subset spent assigning tasks and observing flights. The third time column includes training, verification and compression of the policies. An incomplete final flight consumes steps but has no outcome.

**Storage and time.** Runs from 1000 use a four-digit namespace and a 65,000,000 byte raw-data limit. Earlier three-digit budgets remain scoped to their existing series. Added to the 162,934,973 bytes since 013 at the start of this study, this limit stays under the repository's 225 MiB incremental ceiling. The four-digit limit counts incomplete files too. Reports and source archives are separate from this raw-data limit. `--minutes` bounds a command. Each atomic batch checks the same deadline and a shorter 165-second deadline. A root `STOP_REQUESTED` file remains in place and pauses work at a batch boundary. A local active round also limits the clock. Completed rounds leave the public commands usable.

**Development order.** Use `python run.py adapt develop NUMBER --resume --minutes 20` to continue a registered development run. The command first binds a new configuration and the relevant implementation hashes if needed. It trains in dyads, verifies saved work, locks the complete roster, scores development starts and writes a summary. `--max-batches 1` limits new training to one batch. `summarize` reads the saved records and checks the existing summary. The development score files use the same directory layout as confirmation. The panel label determines which pool can be loaded.

A development training log contributes at most one count at each visit to a particular state. For each of the three actions there are four counters, in order. They count attempts, landings, attempts followed only by greedy choices, then landings among those attempts. Only completed clock flights on LD contribute to fitting. The current action can be exploratory. The estimator groups logged visits by visible height and velocity and looks for the lowest observed fuel with a specified number of successful flights for each action. A missing observation carries no information about physical feasibility. The student receives a grouping of fuel, never the actions or the observed landing counts.

## Validation and equivalence

```sh
python run.py adapt shortlist 1040
python run.py adapt select 1040
python run.py adapt shortlist 1041
python run.py adapt select 1041
python tools/adapt_parity.py
python tools/adapt_parity.py --validation
```

On a checkout these commands verify saved choices or training. In a new validation, the development and selection steps are separated. Run `prepare` after the shortlist, freeze the input files, then complete `develop` on that panel before `select`. The selected teachers and maps in [1041](../runs/1041/choice.json) and [1040](../runs/1040/choice.json) determine [1042](../runs/1042/manifest.json). No LH evaluation enters that choice.

The original student remains the reference for replay. The [optimized path](../autocurriculum/adapt/efficient.py) precomputes the common exploration probabilities, orders comparisons explicitly to preserve legal tie breaking and keeps the three action values in the current row. A student's initial table, random streams and classroom are newly constructed on every run. The [equivalence check](../tools/adapt_parity.py) alternates the order in which the two engines run. It compares complete canonical histories, every numerical table, the results of the independent training audit and the recorded scientific data. Execution times are outside the scientific digest.

On four sampled development dyads from 1001, 1040, 1021 and 1023, all 22 students agreed. The reference path took 6.318 seconds in total and the optimized path took 3.285 seconds. Adding the same 9.423 seconds of audit to each yields a 19.27% reduction for this sample. This timing excludes file I/O, initial data preparation and canonical comparison. The process peak was 51,965,952 bytes. Timings vary by machine. A separate LT check compares the entire ordered donor and recipient batch, including the two students under each of the nine conditions.

## Confirmation workflow

On an existing checkout use `python run.py adapt replay 1042 --batch KEY` with one key from the [enrollment](../runs/1042/manifest.json) to rerun a training batch under the original implementation. The following sequence describes a fresh run. On existing records, completed work is verified and reused.

```sh
python run.py adapt prepare 1042
python run.py adapt train 1042 --resume --minutes 25
python run.py adapt lock 1042
python tools/adapt_lesson.py 1042 --record
python run.py adapt score 1042 --minutes 25
python run.py adapt summarize 1042
```

Preserve enrollment before starting training. Repeat the bounded training command while any of the 576 receipts are absent. Save the complete lock in version control **before** starting the scoring phase. The lesson command replays training only. The chosen example is the first observed residual selection, in enrollment order, whose cost-based decision differs from minimizing coast count on the same menu. It records the actual prefix and source, including an observed crash if one occurs. Its outcome is never used to choose the example.

The scoring command takes the sealed list for the registered split, a policy snapshot at each checkpoint and one fixed height-shift list for the endpoint. It writes a separate verified file for each dyad. Interrupted scoring resumes missing batches with the same command. A complete inventory cannot be reopened to replace a flight. `summarize` reads outcomes and recomputes the prespecified LH statistics. It does not invoke the learner or score a policy.

## Replay an exported course

The [worked training decision](../runs/1042/lesson.json) and [its full schedule](../runs/1042/course.json) are derived before scoring, after the training lock. The replay viewer exposes that one sequence under Teaching evidence. The exported schedule contains no flight outcomes, commands, labels from a solver or Q values. Lesson pairs are zero-based bucket and task indices in the registered training pool. Each entry in `starts` is the number of actions already used when the corresponding lesson began. The learner receives only the ordered IDs.

```sh
python run.py adapt replay-course 1042 --file report/adapt_course.json
python run.py adapt export 1042 --batch LH01-3329886138-3167211951 --member B --method shadow --file exports/shadow.json
python run.py adapt replay-course 1042 --file exports/shadow.json
```

Choose any key from the [manifest](../runs/1042/manifest.json), member A or B in that order, and any registered method. An export regenerates the training stream from the enrollment, including the opposite student’s live tape for a peer. It requires a byte match to the audited source, then checks that the student retrains with the teacher disabled. On replay, neither the donor nor the instructor is executed. The budget, chronological lesson boundaries, all commands and outcomes, 21 numerical snapshots and all greedy action sets must match. The command refuses a different existing export. Put a file downloaded from the page under `exports/` to use it by its relative name. All reproduction work is outside the measured student budgets.
