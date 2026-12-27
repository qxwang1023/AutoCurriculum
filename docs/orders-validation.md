# Numerical checks and witness definitions for 1148

[Registered plan](orders-protocol.md) · [Secondary measurements](orders-extensions.md) · [Fixtures and controls](orders-checks.md) · [Post hoc follow-up](orders-followup.md)

These are engineering and diagnostic checks on the existing SH and SC panels. They cost no new practice. The six common-order comparisons, observations, intervals, and decision gates stay fixed. This document describes what the checks do. Use the handoff and the release notes to see which checks were actually completed.

## Evidence boundaries

The frozen calculation is separated from its readers. Each stage has a manifest with input and computation module digests, a named file for each registered partition or complete-panel calculation, and an index. The two index digests have different purposes. The scientific hash combines the ordered keys and individual result hashes. The file hash also reflects the local operating receipts. A different binary compressor or a different machine time should leave the scientific result unchanged. A copied record with the wrong partition key, missing policy, changed binding or extra trailing stream cannot stand in for an observed case.

The original observer opens all historical arms. The intervention observer keeps only the registered arms and two specified SC starts. These two populations have different numbers of flights and different counts of completely unique trajectories. The primary denominator is 36 whole SH partitions with the recorded 20 paired students per arm. A count of rule replays never supplies the denominator for an interval.

The secondary whole-curve pass batches by original dyad. Its small split receipt measures only the reduction after ten dyads, and its CLI reports inclusive split time, total elapsed time, longest batch and peak process memory. Individual examples and export tables can be reconstructed from the recorded policies. Rendered reports are derived deliverables, outside the raw experiment directory, and are included in the separate product inventory.

## Different ways to reproduce a result

| Object | Production computation | Separate check |
|---|---|---|
| Policy membership and masks | Exact key membership after validated rANS and full history expansion | Read gap symbols and unnormalized frequency counts into one time series per integer row, in `tools/orders_reference.py` |
| Motion | Original integer world with checked shared prefixes | Scalar simulation from launch for every rule, including all negative controls in `tools/orders_verify.py full` |
| First lost landing | Project feasibility routine after each trajectory is fixed | Direct reachability search on remaining fuel and horizon, with divergence position reconstructed by summing velocity changes |
| [Recoverable failures](orders-rescues.md) | Boolean reachability under eligible decisions and a shortest witness at each 012 failure | Backward minimization of the number of non-012 choices in the viewer, plus independent feasibility from the exact touchdown duration |
| Earlier 012 evidence | Original historical observer | `tools/orders_verify.py frames` compares every flag and saved B5 mask sequence at the recorded checkpoints |
| Paired sampling | Random.choices and exact integer partition sums | Explicit uniform draws, index multiplicities and rational bucket sums in `tools/orders_resample.py` |
| [Count sensitivity](orders-joint-sensitivity.md) | Use the original resampling rows to inspect the minimum positive count and the changes with respect to 012 | Integer allocation law and partial-win recursion for all 36-draw sequences, checked against each binomial marginal |
| [Mean sign boundary](orders-sign-tail.md) | Treat resamples as equally weighted ordered words, including tied means | Combine two half-word distributions exactly, check zero atoms on enumerated fixtures and verify both exact percentile positions |
| [Mean versus majority](orders-margins.md) | Compare the size and frequency of split gains and losses for all four SH pairs | Rebuild split scores from failures, verify bucket counts and attribute changes from the action ledger |
| [Separate row priorities](orders-separated.md) | Run 36 pairs of fixed fallback and tie priorities using subsets of eligible orders | Simulate all 46,021,824 outcomes afresh through the JavaScript policy reader and compare ordered hashes |
| Fresh choices | Recursion in units of 1/6 raised to the remaining horizon | Forward rational probability flow from each launch, including all failure mass, in `tools/orders_uniform_verify.py` |
| [Fresh draws over time](orders-fresh-history.md) | Recursion tracking fresh probabilities and the 012 branch at 21 checkpoints and two terminal fuel offsets | Forward propagation of integer mass and a single original-path marker, using the alternate decoder and independent packing checks in `tools/orders_fresh_verify.py` |
| Why randomization differs | Sum exact changes of continuation probability along the six realized paths | `tools/orders_random_verify.py` groups orders by their actual prefix and compares conditional probabilities of eligible actions at each reached state |
| [Fresh missing and tied choices](orders-fresh-scopes.md) | Condition on the first fresh departure from 012 and sum its rational continuation value | Forward propagation tags first departures and separately freezes all later choices. Compare three exact probability numerators per flexible position to the viewer's engine |
| Learning and reserve | Propagate a subset of six priorities at each physical state | Six separate scalar loops in `tools/orders_curve_verify.py`, with rational student minima and a digest of the individual outcomes |
| Post hoc learning mechanisms | Check the actual first departure on each joint change and restart under 012 from that choice | `tools/orders_history_verify.py` plays all 16 assignments separately from launch, compares action logs, identifies first losses and adds rational changes within each bucket |
| Tables | Export from sealed reductions | Independent deductions for every student, including all zeros, and reconstruction from the full event table in `tools/orders_tables.py` |
| Viewer | Standalone JavaScript decoder from the relevant policy histories | `tools/orders_page_check.js` checks the same code against historical streams, binary digests, tables and action-level examples |
| Adjacent priorities | Use all six joint outcomes on every launch | [Swap audit](orders-swaps.md) checks which masks and legal sets can distinguish a pair of neighboring orders and accounts for the three interventions on each launch |
| Lottery signs | Use the recorded exact expectations on each launch | [Conditional score distribution](orders-spread.md) checks polynomial moments, total mass, arm exchange and exhaustive small examples |
| Paired lottery | Draw one common uniform priority per decision tick within the pair | [Matched streams](orders-coupling.md) derive the joint choice law by conditioning on the best-ranked action in the union and verify both marginals |
| Shared steps across the roster | Resolve a common order for each flight step across all students and launches | [All shared sequences](orders-synchronized.md) combine decision diagrams, path constraints and a continuation-probability check for the shorter display |
| Attainable signs | Exact law of the matched and separate lotteries | [Feasible joint choices](../tools/orders_support_bounds.py) propagate sets of terminal pairs without probabilities, and check ties with integer bucket differences |
| [Mixtures of whole orders](orders-mixtures.md) | Enumerate exact intersections of the partition differences over the simplex of shared deployment probabilities | Verify each extremum with an attaining deployment and nonnegative combinations of rows ruling out any stricter bound |
| Repeated starts | Reweight affected buckets simultaneously across SH | [Coordinate audit](orders-coordinates.md) checks independent rational bounds and complete subset coverage |
| SC pressure | Reconstruct actual policy paths from launch | [Necessary actions on SC](orders-pressure.md) use closed-form touchdown constraints and a product of available-choice probabilities |
| Same student and launch | Recover the six-bit landing vector for each member of the contrast | [Paired positions](orders-pairing.md) use raw policy rows and forward probabilities to check table classifications |

The second numerical implementations use the same enrolled students, source bytes and physical law. They share the resource guard, project lock and some input or serialization utilities. Agreement can rule out classes of implementation error. It cannot turn a reanalysis into evidence on new training runs or establish a sampling model for real students.

### Practice and payment

[The separate practice check](../tools/orders_balance_verify.py) decodes all 20 windows of each charged student from little-endian counts, converts the per-student quantities to rational numbers and averages individual shares within each partition and across SH. For both live-to-peer comparisons, the opposite member of the historical dyad must have exactly the advertised donor length. The shorter tape is a prefix of the longer one. Each bucket count must therefore fit, task total variation must be at least the bucket total variation and at most one minus the overlap, and each reused draw must cost between one and 24 steps. The compact record includes total variation units and donor lengths, without a new training replay. This check verifies those summaries and necessary conditions. It cannot recover every training action from the window totals.

### Reproduction

Open [the viewer in English](../report/orders.html?lang=en) or [in Chinese](../report/orders.html) with a local browser. To recheck the study in a checkout with the historical data, run the following commands one at a time. The analysis, cross-checks and report builder use Python's standard library. Each `--minutes` argument is a wall allowance for the full command. The individual batch guard stays at 165 seconds or less.

```shell
python run.py orders findings --minutes 10
python run.py orders analyze --verify --minutes 10
python tools/orders_balance_verify.py --report
python tools/orders_verify.py full --minutes 120
python tools/orders_verify.py frames --minutes 160
python tools/orders_uniform_verify.py --minutes 100
python run.py orders fresh --verify --minutes 120
python tools/orders_fresh_verify.py --pilot
python tools/orders_fresh_verify.py --minutes 120
python tools/orders_fresh_verify.py --table
python tools/orders_rescues.py --pilot
python tools/orders_rescues.py --minutes 60
python tools/orders_curve_verify.py --minutes 180
python tools/orders_history_verify.py --minutes 180
python tools/orders_random_verify.py --minutes 120
python tools/orders_fresh_scopes.py --pilot
python tools/orders_fresh_scopes.py --minutes 45
python tools/orders_spread.py --size
python tools/orders_spread.py
python tools/orders_coupling.py --pilot
python tools/orders_coupling.py --size
python tools/orders_coupling.py --detail --minutes 60
python tools/orders_swaps.py --pilot
python tools/orders_swaps.py --minutes 40
python tools/orders_reachability.py --events
python tools/orders_pressure.py --pilot
python tools/orders_pressure.py --detail
python tools/orders_tables.py --exact --minutes 15
python tools/orders_omissions.py
python tools/orders_coordinates.py --pilot
python tools/orders_coordinates.py --size
python tools/orders_coordinates.py --certify
python tools/orders_coordinates.py --maps
python tools/orders_sets.py --size
python tools/orders_sets.py --detail
python tools/orders_sets_verify.py
python tools/orders_pairs.py --direct --pilot
python tools/orders_pairs.py --direct --detail
python tools/orders_mixtures.py --pilot
python tools/orders_mixtures.py --size
python tools/orders_mixtures.py --certify --detail
python tools/orders_joint.py --pilot
python tools/orders_joint.py --size
python tools/orders_joint.py --detail
python tools/orders_count_proof.py --pilot
python tools/orders_count_proof.py --minutes 10
python tools/orders_sign_tail.py --pilot
python tools/orders_sign_tail.py --size
python tools/orders_sign_tail.py --minutes 20
python tools/orders_sign_joint.py --pilot
python tools/orders_sign_joint.py --size
python tools/orders_sign_joint.py --count --minutes 65
python tools/orders_word_witness.py --pilot
python tools/orders_word_witness.py --detail --minutes 15
python tools/orders_margins.py --pilot
python tools/orders_margins.py --detail
python tools/orders_separated.py --pilot
python tools/orders_separated.py --detail --minutes 28
python tools/orders_prefixes.py --pilot
python tools/orders_prefixes.py --detail
python tools/orders_text.py
python run.py orders report --verify --minutes 90
```

### Checks on the released files

The full Edge 159 pass used the actual `report` directory. It completed 14 modes, including 27 direct guide links and all 107 example types in disjoint groups of 36, 36 and 35. Those groups closed normally. The earlier preview shutdown failure remains recorded above. The release pass verified 144 chart selections, 24 width and language combinations, all 21 time points, two fuel shifts, 87 exact mixture thresholds, 24 interaction totals, 60 case addresses and 864 step-synchronized combinations. It checked both languages, invalid locations, truncated policy data, three forms of damaged export, paired playback with and without reduced motion, the independent checksum window and ten saved data files. No external requests or uncaught errors occurred.

The final guide includes four new direct cases relative to the 23-link preview. Two SH19 links distinguish a first-step tie from an absent row. The SH29 link checks that choosing 2 from {0, 2} consumes a split's lead. The SH28 link checks two successive tied decisions and loss of reachability on tick two. The headless browser downloads the individual trajectory and verifies the actions and outcomes in each case. [The guide](orders-guide.zh-CN.md) also shows why changing a fallback before tie priority is a distinct comparison from changing tie priority alone.

The targeted Python suite completed 328 tests with no skips or failing groups. It excludes routines that train students. The supplemental recovery fixtures check an intact temporary file, an incomplete temporary file, a simulated stop before promotion, and interruption after the last unit before sealing. The tests verify byte counts, modification times and idempotent reuse. The actual interruption in SC01 is separate evidence. The stop flag in the fixtures lives under a synthetic temporary root.

The original 030 source archive, 645 members, 35,255 indexed measurements and 124 old outputs passed the original package verifier. This took 611.025 seconds across bounded groups, with a 10.115-second maximum and a 49,045,504-byte peak. A separate check of the previous extracted tree matched all 645 source files before testing the 031 extraction.

### Moving the HTML alone

The [official report](../report/orders.html) is 8,679,733 bytes, with SHA-256 `913b273f0cf2bfeeed948a3b129f9b13217c09d317b0b898349c5d379fa8c672`. The standard build produced 12 files totaling 14,275,415 bytes. The release and the checked preview matched byte for byte, including the checksum index. The build took 1,072.091 seconds over 811 bounded jobs, with a maximum job of 3.241 seconds and a 113,426,432-byte peak.

In a new empty project-local test directory, the optional `portable` check gives the browser only a renamed copy called `飞行 对照.html`. It starts at a SH04 tie, compares the paired arms, switches to SC and reloads the location. Then it saves the embedded JSON and all nine CSVs separately and compares their bytes with the release hashes. Chrome 159.0.8154.113 and Edge 159.0.4402.78 both passed offline. The only requested document was that single HTML, with the program and data inside. The local test copy is removed only after its own bytes have been checked.

The checksum index, configuration, receipt and documentation links are relative to the original project. The links in exported tables also use the canonical name `orders.html`. Keep the complete tree with the original filenames for these references. The playback, comparisons and ten embedded exports work without those other files. Both tested browsers use Chromium. This test provides no result for Firefox, Safari or a physical mobile device.

```powershell
python tools/orders_node.py --minutes 3 browser --mode portable
python tools/orders_node.py --minutes 3 browser --mode portable --edge
```

### Reproduction from the local candidate

There are three distinct checks. The package verifier compares archived sources, indexed measurements and existing outputs with a manifest. The [extraction check](../tools/orders_restore.py) verifies a previously extracted source tree, requires the same source bytes in the checkout and runs with the extracted implementation and web templates. The [030 scoring check](../tools/orders_legacy_score.py) uses the older evaluation code for a separate comparison. In each case keep the original runs in place. The source archive by itself does not include the runs.

Start in the repository root, retaining the previous manifests. The incremental storage guard uses `versions/013/manifest.json`. The older score verification uses `versions/030/manifest.json`. For 031 use the standard package tools. Make only one initial extraction, omitting `--restore` if `.work/restore-031` already exists. The package tool refuses to replace an existing extraction. Do not overwrite or modify the archived files to force agreement.

```powershell
python tools/package.py 031 --check-report
python tools/package.py 031 --check-report --restore
python -B tools/orders_restore.py source
python -B tools/orders_restore.py analyze --minutes 10
python -B tools/orders_restore.py report --minutes 90
```

In the local working tree the first step is enough if the checked extraction already exists. For the other commands the launcher retains the checkout's lock and budget. It checks all extracted source bytes, rejects missing or extra files including bytecode in the extraction, and loads the research modules from the separate directory. The sources used to check the recorded bindings in the original tree must also match those delivered in 031. The report step passes the archive's own web assets into the renderer. It compares the resulting files in memory against the released report. No stage of this launcher writes a new experiment or replaces an output. Other accepted stage names include `replay`, `audit` and `uniform` for inspecting the individual calculations. All use verification mode.

Run each command individually. The optional browser checks use existing local programs. A complete machine-readable check without any browser can start with `python tools/orders_quick.py`, `python tools/orders_text.py` and `python tools/orders_tables.py --exact --minutes 15`.

Use `python run.py report --from-study orders --minutes 90` to build just the derived files on a checkout with the completed result indices. The original inputs under 1100, 1142 and 1143 are read in place. The viewer includes its own policy lookup and flight simulation, so a server is unnecessary. For an independent runtime, use an existing Node installation with `python tools/orders_node.py --minutes 90 page --stage endpoint`. The other stages are `masks`, `baseline`, `uniform`, `curve`, `history`, `fresh`, `crossing`, `shortcuts`, `sync` and `separated`. Optional browser acceptance uses the existing project Playwright setup, Chrome or Edge, and no network connections.

For a mechanical check of every SH sign under the two per-tick stream assumptions, capture UTF-8 stdout from `tools/orders_coupling.py --detail` and `tools/orders_pairs.py --direct --detail` in separate local logs and pass those two paths to `python tools/orders_signs.py`, in that order. The probability calculation reserves the literal zero for exact absence. Even probabilities smaller than the smallest positive binary float retain a nonzero decimal coefficient. The checker requires two methods, four contrasts, three signs, 36 partitions and the pooled result.

The `mixtures` browser check compares all exact ties on deployments switching between 012 and another single order. Compare its `exact cuts` digest with the one emitted by `tools/orders_mixtures.py --certify`. The browser uses integer arithmetic for signs. Rounding a label to four decimals never changes which partition is shown as tied.

## Development record

On 2026-12-27 at 22:22 +08 a synthetic mixture test incorrectly required unequal certificate weights for the rows (−1, 2) and (1, −4). Their unweighted sum (0, −2) already prevents two strict wins. The test keeps this equal-weight example and adds (−1, 2) and (2, −5), for which 2 to 1 is sufficient and equal weights are insufficient. The solver and all recorded data stayed unchanged. This preceded any empirical mixture search.

On 2026-12-27 at 19:13 +08 the first timing attempt of `tools/orders_history_verify.py --pilot` stopped on a type error. The independent reader supplied the original five-item record. The verifier expected an expanded mapping with one array per checkpoint. It now reads and validates the original 21 × 355 character stream and slices it in the original bucket order. The repeat of the same SH01 timing dyad evaluated 477,120 assignments. Both timing attempts were discarded. This was before any `history` split was written. It did not change the input or production computation, and no primary result depends on it.

In the first offline preview, the assertions in the basic and case-link checks completed. On Windows the browser launcher then remained in shutdown. We ended only those test launchers and discarded both attempts for acceptance. The Python wrapper now limits each browser invocation to 145 seconds, including shutdown. The initial English-only check incorrectly counted the Chinese language switch as untranslated text. The replacement asserts the exact switch text and language, and checks for any other visible Chinese text in the English view. A separate keyboard check verifies that skipping to the comparison retains the selected flight address. No policy or outcome was changed by these fixes.

The first Edge preview completed all 107 case types but exceeded the shutdown allowance. This is a failed invocation. Case links can also run as disjoint parts with `--mode cases --part 1/3`, then `2/3` and `3/3`. Their positions are assigned round-robin in catalogue order. The default `--mode cases` checks every type. No omitted or timed-out part counts as successful. Acceptance requires all parts, including browser exit, or a successful full run. The launcher can check several named modes in sequence, for example `--mode language,responsive`.

In a local preview only, adding the shared-step grid left an index entry for the old JSON. The second `sync` check stopped at the hash mismatch before reading any outcome. The previous index was saved alongside the failure log. The old projection, added grid, analysis digest and complete embedded data were verified separately before correcting the preview index. Both subsequent passes checked the 31,104 split values against policy-derived outcomes. The last pass included all 432 flights for the two third-step examples. The production writer validates the complete set of filenames, hashes, lengths and embedded data together before publishing locally. Historical reports and the study records never entered the scratch writer.

## Additional diagnostics after the endpoint results were opened

The [prefix audit](orders-prefixes.md) follows every changed priority through each actual switch and then reverts to 012. It checks the same effects against the 25 possible time cutoffs, including zero. It also enumerates competing shortest explanations independently of the suffix optimization.

### Exact empirical quantiles

The original numerical audit enumerated small marginal distributions only. The 012 and 021 empirical lower quantiles differed by one bucket-5 count from the lower endpoint of the 64,000 sampled draws. Four other columns exceeded that audit's grid limit. This motivated a separate precision check for all six orders. No draw, order, interval, threshold or decision was replaced.

For one column of integer split differences, subtract its smallest value and divide by the common spacing. Treat the resulting integers as exponents and their multiplicities as coefficients. Raising that polynomial to power 36 counts the entire marginal empirical resampling law. A coefficient cannot exceed the total number of ordered draws, 36³⁶. The packed representation uses enough whole bytes per coefficient to avoid carries. The calculation checks the total mass and both first and second moments. Take the first value where the cumulative mass reaches 1/240 or 239/240. A sparse dictionary convolution supplies a separately implemented check. Exactness concerns only the empirical distribution conditional on these partitions. It does not imply exact coverage of an unknown population.

The sparse integer computation agreed exactly with the packed polynomial computation on all twelve marginal endpoints. Each row uses the empirical resampling distribution of the 36 entire partitions. The largest discrepancy from the registered 64,000-sample estimate is 0.000794 pp after rounding. Both calculations give a positive lower endpoint for every order. The registered lower bound remains +0.062908 pp.

| Common order | Registered interval, pp | Exact empirical quantiles, pp |
|---|---:|---:|
| 012 | [0.083333, 0.230952] | [0.084127, 0.230952] |
| 021 | [0.083333, 0.230952] | [0.084127, 0.230952] |
| 102 | [0.063507, 0.224858] | [0.063971, 0.224858] |
| 120 | [0.064286, 0.224858] | [0.065019, 0.224304] |
| 201 | [0.062908, 0.223824] | [0.063282, 0.223270] |
| 210 | [0.063522, 0.224603] | [0.064076, 0.223854] |

### How few decisions can explain an observed flip?

For a flight with an observed change in success, compare two decisions at each state reached by the frozen student. One is the decision under 012, the other under the selected order and intervention scope. A step costs one only when a different thrust is applied. Requery the policy after the step. A backward recursion finds a shortest list of overrides producing the observed alternative binary result, with ties broken by the earliest sequence of step numbers and actions. The first divergent action alone is an immediate certificate when it suffices. Replay every certificate on the original student. A forward search over smaller budgets is available in the JavaScript check.

This is a retrospective explanation of an already observed flip. The search does not use the physical reachability solver. Its result does not enter the six common rules, the historical flight record or a teacher's decision. An override list may change an action later than the first divergence of the full rule. “First change only” in the viewer always means just the actual first divergence followed by 012. The SC local positive control narrows that diagnostic further to a missing row at the first step of (15, −4, 8).

### Event accounting

Each event row belongs to a particular partition, student seed, arm, launch and changed rule. Several assignments can alter the same flight. First-trigger attribution groups changes by the recorded type at the common prefix. The first-versus-later calculation compares original, isolated and full outcomes. Either decomposition sums to the full change. The factorial interaction uses the four complete outcome indicators for 012, empty only, tie only and both. That interaction belongs to a third calculation. Adding these three descriptions would count the same trajectories multiple times.

### Physical checks independent of the student

At touchdown the pre-impact height is a positive integer, the new height before clipping is nonpositive, and a soft landing requires the new velocity to be at least −1. These facts force the final velocity to be exactly −1 and the final unclipped height to be zero. Over t actions starting at velocity v the total thrust paid on a landing is therefore t − v − 1. A successful continuation can take at most f + v + 1 steps given f remaining fuel units. Thrusts are nonnegative. If the full cost fits, every earlier prefix is affordable as well.

The viewer uses this bound to count safe action strings by their next thrust, disregarding preferences. The count stops at first contact. It includes every currently legal continuation in the physical model and has no probability interpretation. A physically valid action can be unavailable to the policy because of a strict maximum.

The independent [state graph](../tools/orders_reachability.py) starts from all actual SH and SC launches, including the two registered SH fuel shifts. It follows legal decisions only, checking the world transition, affordability and terminal priority at every reachable state and time. It then propagates the number of landing sequences and their possible durations backward with actual fuel, comparing each winning action set to the original scalar solver. For each exported departure, a state with zero continuations must have lost the landing before the departure. Otherwise a choice without a safe continuation loses it immediately. A choice with one or more safe continuations can only fail later. The [JavaScript check](../tools/orders_physics.js) uses the duration bound and compares a digest over the entire ordered state graph. All checks run after policy decisions have been fixed.

### What does agreement across six rules mean?

The registered decision asks for at least 27 positive partitions in each column. An additional six-entry sign pattern records which of the same partitions or students led in all six, tied in all six, were behind in all six, had wins and ties only, had losses and ties only, or took both signs. This descriptive overlap does not change the gate. Individual reversal links use the earliest launch in enrollment order contributing in the direction of the changed student-level sign. Both arms retain the same student, launch and checkpoint. An example need not explain the entire change by itself.

### Same physical launches across studies

This descriptive check was added after seeing the aggregate endpoint results, before computing the new decomposition. It uses **SH only**. It addresses whether a difference is concentrated in the two physical starts that were also chosen for the SC pressure test. Use all four existing SH contrasts and all six common orders at 40,000 steps, changing both missing rows and ties. Assign SH positions to the two specified launches separately, other launches with exactly one physically viable first thrust, and remaining launches with several viable first thrusts. Keep their original bucket weights so that the four contributions sum to the observed difference. The physical groups describe the original state and never change a decision.

As a sensitivity check, omit the two named coordinates jointly wherever they occur in SH. Renormalize only the affected bucket in each affected partition. Keep all students and all partitions, and count zeros. The main estimates and decision use every launch, including both named coordinates. This is an additional diagnostic with no new tests or thresholds. SC students, launches and their outcomes do not enter any of these sums.

### Reconstructing the early crossing

The step-6,000 sign change was noticed in the descriptive time courses. We then wrote the [follow-up note](orders-followup.md) and added `history`. The two primary arms use 10,735,200 student, start and checkpoint combinations. Each contributes 16 binary results, an indicator of each joint departure, and, where applicable, the pre-decision state and mask, competing actions and first irrecoverable ticks under the three paths. The hash in each record commits these in the original enrollment order. Only the completely unallocated initial table can be shared across students in that partition. Its changes cancel by construction. The reference reader does not take this shortcut.

Exact storage uses the five-bucket denominator `S = 5 × lcm(107,89,71,53,35)`. The absolute difference of two changes summed over a partition is bounded by `40S < 2^39`. Each signed lane therefore fits five bytes. After leaving out the identities at step zero and under 012, there are 20 times, five orders and four independent change terms, or 2,000 uncompressed bytes per partition. Every delta uses the sealed six-order curves for that same checkpoint. The release table [orders_history.csv](../report/orders_history.csv) contains one row per order at each of 21 checkpoints and for the integrated area, all marked `post_hoc`. Its `delta` is the actual joint gap. Its `change` subtracts the original gap at that same time. `empty`, `tie` and `interaction` sum to `change`. `by_empty` and `by_tie` also sum to `change`, as do `once` and `later`. Suffixes `_units` and `_pp` distinguish exact integer numerators from values in percentage points.

The [two cutoff schedules at 6,000 steps](orders-crossing.md) also have an independent audit. The Python reference reads the actual model, computes the first irreversible step and reruns from each affected launch at physical cutoffs 0 through 24. The page engine changes the suffix after each marked action. Both produced the same ordered digest of 3,067,200 outcomes and 71,286 local changes. A separate digest covers the 300 integer gap numerators at all clock settings. The browser checks cover representative cases. Cross-language enumeration of all individual outcomes runs under Node with the embedded policy table and the engine from the same HTML.

### Rechecking the original order on the complete archive

The [scalar reader](../tools/orders_verify.py) in `frames` mode completed SC01–SC16 and SH01–SH36 on the original 012 rule. Every landing flag in 46,519,200 launches at the 21 checkpoints matched. The reader took 212,258,057 flight steps. Where a B5 mask sequence exists it compared every mask in order and the length, with 476,000 successful comparisons. Some historical arms store only their final B5 sequence. No sequence was imputed for a missing checkpoint. These numbers deliberately cover a wider population than the interventions on final SH and the two SC stress starts.

The run took 1,482.013 seconds across bounded jobs. The longest individual batch was 4.478 seconds and the process peak was 34,299,904 bytes. A partition timing in the log includes all constituent dyads. To check one partition, for example, use `python tools/orders_verify.py frames --first SH07 --last SH07 --minutes 10`. The verifier uses the archived membership, the original starting assignments and its own decoder and state transitions.

The [full read](../tools/orders_verify.py) independently decoded all 130,582,836 policy masks in 131,040 student checkpoints and verified 2,213,201 original landings from 2,215,200 historical endpoint launches. On the narrower final intervention panel, each of 1,278,384 starts was flown under 16 assignments. Among these starts, 1,274,889 followed only unique first choices on the original path. This includes 354 failures. All 19,123,335 comparisons of those strict paths with the other assignments preserved the full path. The complete endpoint check took 998.631 seconds, with a longest job of 3.032 seconds and peak memory of 35,229,696 bytes.

The [page engine](../tools/orders_page_check.js) separately recovered the six-bit outcome for each SH start, all 21 checkpoints and two fuel shifts. It used 360 archived groups of two students per arm and 3,600 enrollments across the five arms. The 176,364,000 complete flights matched the original split digests in enrollment order. The JavaScript process ran for 516.876 seconds with a maximum job of 1.788 seconds and peak memory of 295,350,272 bytes. This check measures the same terminal indicators used for the integrated curves. It does not add students to the original sample.

### Running the same history in the offline viewer

The 21-checkpoint two-arm history used 360 dyads and 1,440 SH enrollments on 089. The independent browser engine flew all 16 assignments at every start. All 36 partition hashes agreed, including **171,763,200 complete flights**, 2,554,403 priority departures and 505,085 changes in landing outcome. Several assignments can depart from the same position. These counts must be interpreted as records of comparisons. The denominator for the primary intervals is still 36 paired partitions. Node used 476.425 seconds across 397 units. The longest took 1.843 seconds and peak memory was 277,188,608 bytes.

```powershell
python tools/orders_node.py --minutes 120 page --stage history
python tools/orders_node.py --minutes 120 page --stage curve
```

For the two-arm display, different actions can change both outcomes in the same direction. The paired result line keeps the two arms visible alongside the selected student's two paths. A transition from both landing to neither landing changes the two landing rates equally. That position contributes no change to the paired difference. Switching arms holds the seed, start and checkpoint fixed. The local first-change illustration affects only the selected path. The aggregate chart always uses the indicated full decision convention.

### Offline acceptance and defects found in the preview

The final local preview passed all 13 Chrome modes with networking disabled. The 144 chart selections include all four SH comparisons and the four SC outcomes in every intervention and order. The browser matched the intervals where applicable, as well as the win counts and individual split values. All 107 case types passed in parts of 36, 36 and 35. The separate guide check opened each of its 23 examples in a fresh document. For SH04 seed 5888858693 the controls verified both original landings and all three changed ordered pairs under missing-only, tie-only and combined intervention.

The first English control scan treated a separate HTML label as missing and tested links inside panels that had closed during navigation. A diagnostic run confirmed the slider's associated label and the closed panel state. The corrected check opens every panel after each switch, checks native labels, tests for unnamed accessible controls and inspects visible accessible names and values. That last check found a real bilingual playback label persisting in English. Both languages now update the label and the current step. Language checks, tab navigation and layout including unbroken headline numbers passed across 24 language and width settings, from 320 to 1,920 CSS pixels.

An early local download test timed out on JSON. A separate probe showed that Chrome navigated to both JSON files but downloaded CSV. This prevented staying on the flight while saving data. The viewer now embeds the results JSON and nine CSV files as compressed byte streams. On export it verifies the byte length and SHA-256 before creating a local file. The independent [checksum index](../report/orders_index.json) covers the page itself and opens in a separate tab. No network request is needed. Three altered payloads in test memory, with corrupt bytes, hash or compressed data respectively, were refused. The tests also cover mismatched summary and policy data, an extra trailing compressed byte, incomplete deliveries and existing conflicting files.

The old study was retested with its saved records. The two original smoke entry points agreed on 1,782 feasible starts. The 009 resume check reused all 320 jobs with zero new jobs. The 030 offline page passed its original assertions for both languages and ten widths, 21 checkpoints, all 20 comparisons, seven practice comparisons, both share definitions, eight curve modes, 288 recorded candidate examples, five direct links, invalid input handling and 19 downloads totaling 6,123,634 bytes. The demo's help was tested. Training commands were excluded.

With the project's optional browser setup, run one command at a time. Each invocation has a 145-second limit including browser shutdown. For slower systems run each named mode separately. The routines check real files under `report` unless the explicit development option `--preview` is used.

```powershell
python tools/orders_quick.py
python tools/orders_recovery.py
python tools/orders_node.py --minutes 4 engine
python tools/orders_node.py --minutes 3 browser --mode basic,language,responsive
python tools/orders_node.py --minutes 3 browser --mode cases --part 1/3
python tools/orders_node.py --minutes 3 browser --mode cases --part 2/3
python tools/orders_node.py --minutes 3 browser --mode cases --part 3/3
python tools/orders_node.py --minutes 3 browser --mode matrix,guide
python tools/orders_node.py --minutes 3 browser --mode timeline,mixtures,interactions,synchronized
python tools/orders_node.py --minutes 3 browser --mode downloads
python tools/orders_node.py --minutes 3 browser --mode failures,playback
```
