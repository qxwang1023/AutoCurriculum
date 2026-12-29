# Decoding the 1150 records

[中文说明](replication-records.zh-CN.md) · [Design](replication-protocol.md) · [Machine-readable rules](../configs/replication.json) · [Enrollment](replication-enrollment.md) · [032 evidence](support-records.md) · [Reader](../autocurriculum/replication/evidence.py)

## What can be checked without training

With a complete checkout at the released revision and CPython 3.14, run these commands from the project root. Use a single process. The project uses only the Python standard library for these checks.

```sh
python -S -B run.py replication preflight
python -S -B run.py replication summary
python -S -B run.py replication summary --json
python -S -B tools/replication_endpoint.py
python -S -B tools/replication_geometry.py
```

The preflight checks the bound files, the evidence chain and the storage limits. The summary uses **7,200 exact counts in 3,600 pairs**, the practice gate and the 032 resampling stream. Each pair covers one of 720 students and one of five buckets. The independent endpoint reader parses the files without importing the study implementation. It reconstructs the historical endpoint from 1148 misses, reads the NH counts as fractions and draws split indices with uniform variates. The geometry check computes the possible fuel expenditures for each start and rebuilds both SH and NH assignments. None of these commands needs to reconstruct a learner.

For the separate fixed course, run `python -S -B tools/replication_readings.py --fixed`. This reads the complete 1150 record chain, including the four pooled practice measurements and five fixed-course success counts. Divide each count by 720 times that bucket's width, then average the five rates. The live counts come from the primary records. These totals identify the mean difference. They cannot recover split wins, confidence limits or the individual fixed-course outcomes. Those require the verified replay. Use `--primary` to read the original comparison without depending on the optional control.

## Check the published sequence

In a full Git clone at the 033 release, run `python -S -B tools/replication_lineage.py`. This [offline reader](../tools/replication_lineage.py) starts at 032, follows the first parent of each revision and compares committed objects with the checkout. It requires the original roster and protocol, the one documented change to the hand example, the supplemental plans in their actual order, and separate commits for binding, training, verification and scoring. It rejects substitutions even if a later commit restores the original bytes. If the clock is present, the primary path check must precede the fixed course.

A source-only ZIP or shallow copy may lack the required commits. History establishes the sequence of recorded revisions. It cannot show when someone first saw a result or rule out private exploratory work. The independent enrollment checks and raw-count arithmetic do not require Git history.

## Where the information lives

A training record is a deterministic recipe. Its inputs include the exact simulator, learner, teacher, student and split seeds, ordering and generation algorithms. Executing it recovers the ordered practice transcript, donated course, 21 numerical tables and all greedy maximizer masks. The evidence binds these values by SHA-256. Decoding costs another execution of practice. Unique students and billed interactions are counted only at first enrollment.

The 1142 format also stores a directly decompressible copy of all sealed greedy masks. On PT01 one such compressed batch of four students alone cost 7,688 bytes. With 17,541 bytes available across all four-digit records, 1150 uses program-based lossless reconstruction instead. **The short hashes cannot reconstruct a policy on their own.** The inputs, exact decoder and matching runtime are essential. If a transcript, floating-point snapshot, action mask, role assignment or required outcome cannot be reproduced exactly, that reconstruction fails. Do not use its results or replace any mismatching record. A valid checksum establishes consistency with this release, without proving independent authorship or wall time.

The official first evaluation is performed on recovered, checked, detached policies after a full separate reconstruction pass. A read-only replay repeats the calculation to check the original commitments. Reports must match the saved observation stream. Neither training nor the decision rule receives the replays as new data. There is no policy or complete observation archive hidden in a report.

## File order and binary layout

All files are in `runs/1150`. Sizes include the label and the 32-byte checksum at the end. Integer and binary64 fields are big-endian. Raw digests are 32 bytes. Textual fingerprints in canonical JSON use lowercase hexadecimal. Numbered files use the one-byte, **one-based** file number as their label. Other labels use the four literal ASCII characters below.

|Sequence|File and label|Payload|Bytes per file|
|---|---|---|---:|
|1|manifest.bin · R150|program identity|68|
|2–37|T01.bin … T36.bin|one training digest and six matching statistics|113|
|38|training.bin · T150|SHA-256 of the 36 T checksums concatenated in order|68|
|39|verified.bin · V150|SHA-256 of the 36 rederived training digests and six full-panel statistics|116|
|40–75|Y01.bin … Y36.bin|ordered outcome digest and 200 unsigned counts|265|
|76|index.bin · Y150|SHA-256 of the 36 Y checksums concatenated in order|68|
|77–82|F01.bin … F06.bin|six fixed-course training digests per file in NH order|225|
|83|clock.bin · C150|SHA-256 of the six F checksums in order|68|
|84|clock-verified.bin · D150|SHA-256 of the 36 rederived clock digests and four full-panel statistics|100|
|85|clock-index.bin · F150|SHA-256 of the 36 ordered clock outcome digests and five pooled uint32 counts|88|

The primary prefix is 13,928 bytes. The optional fixed control adds 1,606 bytes. An additional 265-byte write fits in the 16,000-byte allocation. Each small file is flushed, renamed atomically and checked again. A continuous prefix can be resumed at the next record. An exact temporary file can be promoted after its payload is regenerated. Interrupted, conflicting or out-of-order evidence is preserved and blocks completion. The primary reader can still read a complete primary prefix if an optional file is damaged.

Each separator in the checksum input is a single zero byte. Use 32 zero bytes as `previous` only for manifest.bin. For every subsequent file use the preceding checksum, including at the primary/control boundary. The body contains the label followed by the payload. This example checks the first two links using only the standard library.

```python
from hashlib import sha256
from pathlib import Path

folder = Path("runs/1150")
identity = bytes.fromhex("c92b2af61709b79c60e01f905e138cfe8f9a30ea80fed3ca15b1b69f5866d2ae")
previous = bytes(32)
for name in ("manifest.bin", "T01.bin"):
    raw = (folder / name).read_bytes()
    body, saved = raw[:-32], raw[-32:]
    prefix = b"AutoCurriculum/1150/1" + bytes(1) + identity
    previous = sha256(prefix + name.encode("ascii") + bytes(1) + previous + body).digest()
    if previous != saved:
        raise ValueError(name)
    print(name, previous.hex())
```

The program identity is the SHA-256 of the canonical JSON object assembled by [Study.open](../autocurriculum/replication/protocol.py). It binds the two registration commits, design and roster, two design documents, a sorted digest map of 032 code and inputs, and the eight study modules that implement the numerical work and storage. The 032 inventory and source ZIP have fixed expected hashes. [A second reader](../tools/replication_endpoint.py) constructs the program identity independently. Use the exact checkout bytes. Canonical JSON here is UTF-8, sorted keys, no whitespace, no NaN, with unescaped non-ASCII text and no newline. The published ordered role files use one extra newline, following 1100.

## Training, observation and trace commitments

- Iterate over adjacent pairs. Within a pair the order is live A, live B, peer A, peer B. For the control it is clock A, clock B. Hash the canonical array of the job, raw history and donor tape for every member. The job is the split, learner seed, arm, first seed and partner seed. The raw history includes the records, decisions and full-precision snapshots. No timing field enters this digest.
- For each arm in order collect one [1142 proof](../autocurriculum/support/records.py) per student. These hashes commit the entire audited row, substituting the SHA-256 of the decompressed policy stream for its compressed representation. This avoids binding the scientific values to a particular zlib encoder. The [split training digest](../autocurriculum/replication/practice.py) hashes the array of split name, practice-list hash, ordered job hashes and arm/proof arrays.
- Matching fields in order are mean draw TV, maximum full-course draw gap, mean paid-step TV, maximum full-course step gap, mean donor overlap and mean task TV. The clock omits the last two. The pooled gate is recomputed from individual shares. Averaging split-level TV distances would change the estimand.
- For the ordered outcome digest, iterate over students and then arms. For each, feed canonical JSON `[split, seed, arm]` directly into a single split SHA-256 stream. Append all 21 frames, in time order. Each is 355 unsigned 16-bit words in the sealed bucket and launch order. Bit zero is 012. Bits 1–5 vary empty rows only, bits 6–10 vary ties only and bits 11–15 vary both. Within each block use 021, 102, 120, 201 and 210. One means a soft landing.
- The 40,000-step event is `(word & 0xf801) == 0xf801`. Store one unsigned byte per count, ordered by student, bucket, then live and peer. Bounds are 107, 89, 71, 53 and 35. A count of zero is a valid measurement. Missing evidence is an error. The fixed control retains a single ordered stream commitment and the five pooled counts. A complete clock replay is needed to recover split-level results.
- The [direct path audit](../tools/replication_verify.py) additionally hashes the same student headers followed by all trajectories in frame, launch and bit order. Each action contributes a byte `4 * maximizer_mask + thrust`. A missing row has mask 0. Each path ends in 128 for a landing, 129 for a crash, 130 for escape or 131 for timeout. Starting from the recorded launch, all intermediate integer states follow from these decisions. The active orders and successful orders must agree at every reachable node in the fast evaluator, even when the same final outcome could follow a different action.

## Slower checks

```sh
python -S -B tools/replication_verify.py --pilot
python -S -B tools/replication_finite.py
python -S -B tools/replication_bridge.py --first SH01
python -S -B tools/replication_bridge.py --all --minutes 180
python -S -B tools/replication_calibrate.py
python -S -B run.py replication replay --split NH01 --reference
python -S -B tools/replication_verify.py --first NH01 --last NH02
python -S -B tools/replication_verify.py --all --minutes 240 --receipt check
```

The excluded PT01 pilot ends a worker with exit 73 after it transmits the original practice bytes over a pipe. A fresh process recovers the same bytes and compares the reference trainer, then runs flight checks only on development starts. The historical bridge checks every selected 1142 row against the original transcript proof, independently decompresses both policy streams and checks the 1149 ordered outcome commitment. The direct NH replay requires the complete primary index and uses the reference learner. An incomplete range supplies no estimate. Use `--clock` in place of `--all` for the separate, full fixed-course verification if clock-index.bin is present.

The final command checks the published census. It recomputes aggregate counts, the SHA-256 of the concatenated per-split path digests and a digest of the full set of split diagnostics. The check uses no saved trajectories, individual policies or second set of outcome records. Only `--receipt write` can add an absent census, and it refuses to overwrite a different one.

`--minutes` limits a whole invocation. A separate guard also limits each practice pair and each student-arm flight audit. On a heavily loaded computer, use `--first` and `--last` to check shorter ranges. A range check cannot issue a full census. If a command times out, count only splits whose entire verification finished, then start at the **first unfinished split**. For an independent end-to-end comparison with the published receipt, use the full command above.

## Calibration before enrollment practice

The hard-exit pilot adds the audited rows to the earlier [timing payload](replication-enrollment.md). All 3,692,499 bytes matched on recovery and on reference execution. Four further runs of this excluded pair used 640,000 steps, bringing total engineering practice to 1,600,000. Mutating a proposed launch, thrust, outcome, numerical snapshot, shared seed, final charge or either donor in separate copies produced eight rejections. The original bytes remained intact.

The finite check covers 64,000 policy lookups, 4,423,680 combinations of state, allowed action and remaining time, 3,040 order decisions, all 65,536 observation words and all 2,097,152 binary histories on the 21-frame grid. The historical bridge reproduced 2,160 previously recorded student arms. It re-executed 86,400,000 practice steps and agreed on all 257,644,800 ordered flights across the two primary arms and clock. The SHA-256 of the canonical JSON object mapping the 36 SH labels to stream digests was `9f5497e4d250e908b9383e048c6bd9e79dd9ed0d32c0468e442822ab6c3cf087`.

The separate calibration used the archived policies directly. All 720 SH students, the 36 split histories, both areas, six individual contrasts, changes by scope and event counts agreed with 032. Omitting one coordinate at a time reproduced all 3,564 historical entries across the two checkpoints. This pass checked 171,763,200 ordered flights with zero training steps. Its derived analysis digest was `00d277292bc317850b37f048e60998910d62616d669e96040614ad2d85dc6905`.

## Check the shared teacher independently

Both Python trainers call the same classroom. An [independent JavaScript implementation](../tools/replication_learner.js) rebuilds the practice population, random streams, completed-episode history, 1127 ranking, reciprocal tapes, student choices and 21 binary64 tables. It receives the pair identifiers, split seed, list checksums and bucket probabilities. Only the practice pool reaches the students. Python waits for the child to exit before auditing and encoding its transcript. Another child receives detached policies for flight verification. The processes exchange data in memory.

A [separate accounting check](../tools/replication_tapes.py) expands the episode lengths in the JavaScript logs, marks only the first tick of each launch and counts both streams in 2,000-step windows. It verifies every delivered task, including the order of a repeated tail. For donor and recipient draws of lengths `m` and `n` with task counts `x` and `y`, it computes the common mass as the sum of `min(n*x, m*y)` divided by `m*n`. Subtract that mass from one to recover task TV. All multiplications and additions use integers before the final division.

With a local Node runtime, run these from the checkout root in order. The first two checks require no NH score. The last two compare the full primary and fixed-course streams with the released records and report.

```sh
python -S -B tools/replication_node.py sampler
python -S -B tools/replication_languages.py --pilot
python -S -B tools/replication_languages.py --train-js --all --report --minutes 150
python -S -B tools/replication_languages.py --train-js --clock --report --minutes 120
```

The sampler check matched 756 identifiers, 111 ordered role lists including the pilot, 15,360 menus, seven tape sizes and 64,000 fuel keys. On PT01, the JavaScript and reference Python histories agreed for live, peer and clock. These two practice passes added 480,000 engineering steps to the pretraining subtotal of 1,600,000. They added no students to the study. The replays still depend on the Python transcript verifier, the recorded probability profile, the archive format and the same design.

The [projection check](../tools/replication_projection.py) also sends the observation words back through an in-memory pipe for one split at a time. The parent verifies the digest again. From the individual 21-byte success sequences it recomputes every exported student field, all eight event counts, first and sustained success times, repeated losses and recoveries, and the two sets of order contrasts. The [practice observer](../tools/replication_observer.py) integrates each action before joining those states to evaluation launches. This checks whether the student had acted at the exact launch, had used its fuel row indirectly, or still had no row. The selection check takes the first eligible case in data order within each stated priority. See the [table guide](replication-tables.md) for the denominators and a short interval calculation.

The projection also counts the four joint outcomes on each student and start before aggregating. It checks all 21 J and S tables, both areas and the final unweighted counts. This can detect a change in which students passed even when both course averages stay fixed.

Compare the two lines labeled `Shared live numerators` in the last two commands. Each control plus its reported split difference has to recover the same live counts. The primary pass checks those counts directly against live practice. The fixed-course pass reconstructs them from another comparison. Matching hashes cover 3,816 integers in split order, comprising 42 checkpoint readings, two areas, 20 bucket readings and 42 priority or intersection readings per split. All are exact numerators in their respective table units.

## Check a complete 032 split in a browser

With Playwright and Chrome installed, run `python -S -B tools/replication_node.py legacy --split SH31`. Add `--edge` to use Edge. Substitute SH32, SH33, SH34 and SH36 in turn to cover the five remaining splits from the earlier page audit. The command downloads no dependencies.

The [browser test](../tools/replication_legacy.js) checks the 032 manifest, old HTML and corresponding 1149 binary. An offline browser opens the original file and uses the catalogue, identities, decoder, fuel grouping and flight simulator embedded in the page. One student pair at a time, the browser computes the outcomes for three arms, 21 frames, 355 starts and 16 rules. The external reader hashes the ordered bytes and compares them with the 1149 commitment. Each SH split covers 7,156,800 flights. No stored landing outcome enters the simulation.

## Which actions leave a soft landing possible?

Run `python -S -B tools/replication_node.py viability` to check the viewer's physical alternatives with no training or student scores. Start from all 2,400 launch candidates, including those short on fuel. Follow every legal thrust for up to 24 ticks. Keep states reached after a mistake until the flight ends.

The [viewer](../web/replication/math.js) tries legal continuations forward. The [inverse check](../tools/replication_finite.py) works backward. With positive integer starting height, a soft impact must end at height 0 and velocity −1. From a successful next state `(h, v, f)` and a thrust `a`, its only possible predecessor is `(h−v, v+1−a, f+a)`. Mark that action if this predecessor is in the preceding layer. At the last tick only immediate soft impacts qualify. Each earlier layer also accepts transitions to already marked states. Compare every mask, including empty sets, with the viewer, the minimum-fuel solver and an independent enumeration of possible fuel expenditures.

The [case check](../tools/replication_casecheck.py) also reconstructs all six priorities in 21 frames for each displayed example, using independently generated policies. It checks the selected step, the exact trajectories, the first different thrust, the first irreversible mistake and the complete loss and recovery history. Physical alternatives may include actions the student would never choose. They are an offline diagnostic.

## Inspect an individual flight

```sh
python -S -B run.py replication case --example prior_1
python -S -B run.py replication case --example prior_1 --order 210 --json
```

An address can also use `--split`, `--seed`, `--bucket` and `--index` together. Buckets start at 1, indices within a bucket at 0. Frame 0 is the initial policy. Frame 20 is the final one. For an address use `--frame` to set the frame. Both arms are reconstructed for the full split before explaining the selected student.

A mask adds 1, 2 or 4 for maximizing thrusts 0, 1 or 2 respectively. Mask 5 gives a choice between 0 and 2. Mask 0 means the row is absent from a complete, checked table. At zero fuel coasting is mandatory even in an absent row. The first differing thrust between arms is `first_between`. The first action that rules out **all** possible soft landings is `fatal`. The `safe` list uses only physics, remaining time and fuel. Some of these actions may have a lower learned value. The student has no access to this solver.

## Check the limits of the metric

For one counterexample run `python -S -B tools/replication_historical.py --witness`. This short Python check opens the frozen SH32 policy at 6,000 steps and enumerates all greedy action sequences from (1, 0, 3). Each line lists the fixed orders that can produce that sequence, followed by the thrusts and the outcome. A sequence labeled `no fixed order` requires changing priority in flight. The path `12000` crashes. Its first two masks are both 7, so a fixed order that chooses 1 first cannot then choose 2. These rows count distinct paths and carry no probability weights.

The six orders each stay fixed from launch to contact. To check what they miss, [one program](../autocurriculum/replication/choices.py) computes attainable endings recursively and compares them with the support of exact uniform tie resolution. A [second program](../tools/replication_branching.js) expands every admissible action forward by tick and marks attainable endings backward. The comparison covers every student and launch at 6,000 and 40,000 steps. First examples are resolved in enrollment order.

The [additional deletion plan](../configs/replication-rechecks.json) was fixed **after training and before scoring**. A coordinate omission removes every copy, restoring equal weight to that bucket. A pair omission removes both partners and restores equal weight to that split. Both use the original 64,000 sets of 36 split indices. JavaScript recomputes the two interval ranks for every omission. Python recomputes every mean and changed split using fractions, then directly resamples the first extrema and the three prior coordinates. The two-coordinate check compares all weighted gaps and vote counts without resampling. These are dependent sensitivity calculations on the same data. They cannot replace the complete-panel result.

```sh
python -S -B tools/replication_historical.py --all --receipt check
python -S -B tools/replication_deletions.py --historical --receipt check
python -S -B tools/replication_languages.py --train-js --all --report --sensitivity check --minutes 150
```

The last command includes the full live and peer check above. It uses verified ordered outcomes in memory for the NH sensitivity calculations. It never saves another set of starting positions or outcome records. Historical SH uses the original misses. Keep the panels separate.

The [reweighting check](../tools/replication_reweight.py) reads the historical 1148 misses and the new launch totals. On common support it evaluates the rates observed in each cohort with the weights observed in each cohort. Those four totals reproduce the frequency and conditional-rate terms in the [cross-panel identity](replication-diagnostics.md). The same check recalculates the final concentration, all the height, velocity, joint height–velocity and bucket omissions, and the three prior cases removed together.

## When does a failed landing become inevitable?

The [additional plan](../configs/replication-decisions.json) was recorded **during blinded offline scoring**. It is descriptive. Restrict attention to final positions where exactly one arm lands under all six priorities. For each losing priority, compare the two flights at that same priority. The first different thrust must occur no later than the first irreversible loss of a physically possible soft landing. To find that moment, allow any affordable future thrust after the action under examination. No action in the actual flight is changed.

At (2, 0, 3) the thrusts `0, 1` give (1, −1, 3) and a soft landing at (0, −1, 2). The sequence `1, 0, 0` reaches (2, 0, 2) and then (1, −1, 2). Both thrusts 1 and 2 still allow a landing there. The chosen 0 gives (0, −2, 2), a crash. The trajectories differ on tick 1 but the last possibility of success disappears on tick 3. Both policies can have unique maximizing actions at every decision.

The [JavaScript reader](../tools/replication_decisions.js) enumerates physical continuations. The [Python reader](../tools/replication_decisions.py) calculates fuel requirements at each successor. They compare the state, time, thrust, mask and viable alternatives for every failed priority. In the summaries, `by_winner.live` counts peer failures at positions where live passes all six. `by_winner.peer` reverses the roles.

* `positions` counts each discordant position once. `frequencies` counts positions with one through six losing priorities. `flights` counts each losing priority once.
* With `k` failed priorities each receives `60/k` units of `position_mass`. For `weighted_mass` multiply by the original bucket weight. The sum of `signed` within any single partition divided by `60 × denominator` must give the original live minus peer difference. Different partitions describe the same positions and must be read separately.
* `mask_classes` refers only to the losing policy at the first irreversible action. `ambiguity` covers its entire flight, including choices made after success became impossible. `same_state_and_action` requires agreement on tick, state, thrust and mask across that position's failing priorities. `same_class` requires only the same mask category. A position with one failed priority satisfies both.

The historical and new checks run with the full commands above. Neither simulation changes the trainee or establishes what retraining would have done.

## How accurate are the sampled interval limits?

Run `python -S -B tools/replication_law.py --fine` to cross-check the interval calculation on each panel. Add `--old-only` to use only the 032 archive. The [registered estimate](replication-protocol.md) always uses the same 64,000 resamples, with zero-based ranks 1,599 and 62,400.

For a separate resolution check, count **all 36³⁶ ordered draws** from the observed split values. Subtract the smallest split value and place the offsets on an integer grid. If `A` counts the multiplicity of each grid position, the coefficients of `B = A^36` count the resampled sums. The [032 routine](../autocurriculum/retention/uncertainty.py) multiplies integers with enough room between coefficients to prevent carries. The [independent reader](../tools/replication_law.py) computes one coefficient at a time from `A B′ = 36 A′ B`. It checks every division, both tail ranks and the total mass.

When the exact grid is too wide, round the offsets down. The largest discarded remainder multiplied by 36 bounds the error in each sum, so both population quantiles of this **empirical** distribution have guaranteed bounds. The finer pass reduces the grid spacing and checks that the bounds intersect. A separate recursion counts draws with at least 27 positive splits. It omits the matching and interval gates. Neither calculation predicts success on another set of students.

## Restore a numbered source package

```sh
python -S -B tools/package.py 033 --check-report --restore
python -I -S -B tools/replication_restore.py view
python -I -S -B tools/replication_restore.py replay --split NH01
```

The first command verifies the archive, records and outputs and extracts to a new `.work/restore-033` directory. Run it only once per checkout. The other commands require every extracted source to match the manifest. They import project modules from that directory and read the indexed records in the checkout. Use `report --minutes 240` in place of `view` to rerun the full derivation and compare every output in memory. The shared repository supplies the input records, previous packages and report bytes. The source ZIP alone lacks these data.

The public checkout is enough to check the scientific calculations. Original Windows timestamps, local process logs and the actual working-set peaks belong to the machine that performed the study.

## Reproduce in a separate study tree

For a fresh reproduction the write stages run in the order `register`, `train --resume`, `verify`, `score --resume` under `python -S -B run.py replication`. Preserve training.bin and all preceding inputs before beginning verification, then preserve verified.bin before scoring. Start in a separate clean reconstruction of the registered revision with 032 assets and no 1150 results. Leave a released evidence tree intact. Use `clock-train --resume`, `clock-verify`, `clock-score` only after the complete primary check. Check the project stop marker before resuming. A stopped command can leave a complete prefix, never a new population.
