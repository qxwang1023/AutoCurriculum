# How the same-launch calculation was checked

[Findings](retention-results.md) · [Commands](retention-replay.md) · [Protocol](retention-protocol.md) · [Evidence layout](retention-format.md)

All checks use the same synthetic students and frozen policies. A second numerical implementation can catch a decoding error or an incorrect denominator. It cannot create another cohort. Formal support depends only on the previously specified SH contrast at 40,000 steps.

## What was fixed when

|Stage|Information already available|Commit or evidence|
|---|---|---|
|Registration|031 estimates, the 6,000-step crossing and (15, 1, 6)|[043b915](https://github.com/qxwang1023/AutoCurriculum/commit/043b915c8532e0c5d9567007f7ce06626f52cab4) and [machine-readable plan](../configs/retention.json)|
|Core calculation|Timing and parity checks on the first SH01 and SC01 teaching pairs|[Implementation hashes](../runs/1149/manifest.json)|
|Further checks|Previous results and study design, before inspecting the first new estimates|[Supplementary plan](retention-checks.md)|
|Post hoc checks|New endpoint and area summaries|[Order subsets and resampling](retention-orders.md), [time decomposition](retention-time.md) and [coarser checkpoints](retention-grid.md)|

The analysis adds no research training steps, teachers or student selections. The 031 decision remains available with its original scope. Recomputing the historical practice comparison matched 36 of 36 splits for live versus peer and 28 of 36 for live versus the fixed clock. Both passed the original aggregate exposure rule. The clock comparison remains exploratory.

## Three ways to check a count

1. **Recover the endpoint directly.** The original 1148 miss list marks failures. The new 1149 outcomes mark successes. At the endpoint the six relevant bits in the old list are 0 and 11 through 15. The [standalone calculation](../tools/retention_endpoint.py) counts positions having none of those failure flags. It also recovers both-arm successes, losses on one side and the two single-scope interventions. All 52 split checks agreed with the new endpoint records.
2. **Start every flight again.** The main computation shares parts of identical subproblems. The [separate decoder and simulator](../tools/retention_verify.py) restarts each priority assignment, including flights that turn out to share all their actions. It rechecks the historical 012 landing flags and the available B5 action-mask sequences. After decoding, it finds the final failure in each history and counts every later checkpoint as sustained. This reconstructs the result of the production backward recurrence by a different route.
3. **Count first onsets.** For a position that first holds at positive frame index t, the normalized trapezoidal area is (41 − 2t)/40. The always-successful case contributes one and a final failure contributes zero. Differencing successive S counts and applying these weights recovers the split vector without integrating a plotted curve. Independent draw multiplicities reproduced the registered bootstrap sums and their ranks.

|Check on the complete enrolled panels|Observation|
|---|---:|
|Student, arm, launch and frame combinations across SH and SC|16,110,864|
|Fixed assignments per combination, with 012 shared by the three scopes|16|
|Directly stepped flights|257,773,824|
|Available B5 action histories compared|152,864|
|Positions whose 012 path had only unique stored choices|15,124,598|
|Unsuccessful positions among those unique paths|14,961|
|Split word-stream digests matched|52 of 52|
|Individual integer fields independently reconstructed|45,432 of 45,432|

For the unique-choice control, all 16 paths must be identical, including unsuccessful ones. No outcome was imputed for an unreadable record. A missing decision row is meaningful only inside a complete verified record. The [small fixtures](../tests/test_retention_flight.py) include an entirely empty policy, zero fuel, ties and attempts to evaluate illegal actions or incomplete evidence. [Storage checks](../tests/test_retention_storage.py) reject incomplete groups and changed study files.

## Interrupted and resumed calculation

An intentional process exit with status 73 followed the first complete SH01 record. A fresh computation from the start reproduced its 2,404 bytes. Resumption kept that record, computed the remaining 51 and completed the index. The [interruption receipt](../runs/1149/interrupt.json) and [recovery receipt](../runs/1149/recovery.json) allow another checkout to compare identities and outcome hashes. Only the original machine could compare the modification time of the same file across the actual restart.

The complete [1149 directory](../runs/1149/) occupies **98,420 bytes** across 52 fixed-width files and four metadata files. The conservative reservation was 107,192 bytes including one additional temporary file. Before this study, the combined four-digit run limit had only 115,961 bytes left. The study leaves **17,541 bytes** under that limit and **8,012,168 bytes** under the overlapping allowance since version 013. Downloadable tables are derived from the indexed observations. An individual trajectory is reconstructed on demand.

The historical panel, the new records, resampling and verification used a single numerical thread. On the reference Python 3.14.6 run, the initial resume pass took 905.544 seconds in 608 guarded batches, the longest 32.055 seconds. The separate full flight verifier took 4,853.716 seconds, with a longest batch of 35.665 seconds. Their observed process peaks were 63,885,312 and 42,246,144 bytes. Times include machine contention and should not be used as a speed comparison.

### Stable identifiers

|Item|SHA-256|
|---|---|
|Study binding with ordered split list and widths|`e12f51b848aeba9ec472511403a7314211dbbe8c81eeae12e8019665e63c93eb`|
|Counts in the [completion index](../runs/1149/index.json)|`721e2601a6e23dff3d921790943e367409f9746814e7d082c5704d3d18d45165`|
|Outcome streams in the same index|`41d898d5008db74465a7f1e4b3062b7f1a12a0edc89f35a21b77110204ce2e64`|
|Summary before supplementary tables|`2802f44ca007ba0b2b0c4666df405b89fb0bb3ddb7219ec1dae8ff9cd60605d8`|
|Paired bootstrap split indices|`5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f`|
|Paired sums for endpoint and sustained area|`cb61feb7ca668ae2cf0109847ae47ce767c87ae7da54ebb49f71927ff98a4aca`|

The [receipt description](retention-format.md) gives the ordering and byte conventions. A hash match establishes agreement with recorded bytes. Interpretation still depends on the definitions, the checks against the previous policies and the limits of this reused panel.

## Independent arithmetic and sampling resolution

The split bootstrap uses 64,000 common index vectors, with the two ranks fixed before the new calculation. To check its computational accuracy, the [distribution checker](../tools/retention_laws.py) directly accumulates the number of ways to obtain each possible sum, one draw at a time. It preserves the multiplicity of repeated entries. For each completed set of 36 draws the masses must sum to 36 raised to the 36th power.

|Measure in points|Lower percentile of the empirical law|Upper percentile of the empirical law|Registered sample percentiles|
|---|---:|---:|---:|
|J endpoint|+0.0822701408|+0.2010332435|+0.0825396825, +0.2007786763|
|S area, exploratory|[+0.3071655565, +0.3073057693]|[+0.4003341950, +0.4004744078]|+0.3074680246, +0.4005404594|

The J distribution has 51,010 distinct sums after exact integer rescaling. For S area the checker rounds each split contribution down on a fixed grid and adds back the largest possible cumulative remainder to get an upper bound. Its 154,223 occupied cells give a maximum quantile uncertainty of 0.000141 points. The brackets bound the exact empirical quantiles to the precision shown. Finite Monte Carlo draws can produce values outside them. These computations measure numerical resolution and Monte Carlo variation on the same observations, without addressing variation across genuinely new cohorts.

The [table checker](../tools/retention_tables.py) independently summed counts for 528 curve rows and 756 split rows, compared all 126 SH order-by-frame differences with 031 and recovered the same six simultaneous endpoint intervals. It also enumerated order subsets over 302 observed pattern tables. The verification uses integer fields throughout, with rounding tested separately when reading the printed values.

## Portable data

The viewer carries a lossless projection of the old policy catalogue. The [browser-model checker](../tools/retention_page_check.js) decoded both archives and found the same 408 teaching pairs, 2,352 student policies across arms and 49,392 saved policy frames on the selected arms. It checked the 15 embedded downloads and all 15 named example payloads. Several names can point to the same case. For example, the first selected peer-only case also belongs to the worst split. See the [file index](../report/retention_index.json) and [example links](../report/retention_cases.csv).

## Coordinates, mechanisms and timing

The [launch checker](../tools/retention_launches.py) makes a separate pass over 8,179,200 early flights at 6,000 steps, using the same reference physics as the direct verifier. At 40,000 it instead decodes the earlier 1148 failure sets. It checks each student's totals and selected terminal examples, then groups the original locations by physical coordinate. Removing the chosen coordinate from every affected bucket and counting the remaining slots from scratch reproduced **1,782 omissions at both checkpoints**. It also checked each cell of the joint 012, missing-row, tie and combined interventions, and the two-time transition table.

For each smaller-panel permutation, the checker picks one uniform remaining index and swaps the last available item into its place. This recovered all 768 signed results from the registered nested samples, including zero gaps. The first attempt stopped at the coordinate stage because a helper tried to open a second batch inside an active one. The corrected verifier uses the existing guard for that work. A fresh pass from the beginning completed in 1,136.642 seconds, longest batch 13.409 seconds. The [regression test](../tests/test_retention_audits.py) exercises the two time points inside an existing guard. None of the interrupted work replaced a recorded outcome.

## Usability checks

The local Chrome test used an offline context and blocked service workers. All 13 scenarios in the [browser checks](../tools/check_retention.js) ran on the displayed data, including the named cases, selection changes, playback, the result chart, a standalone copy and actual file downloads. The test compares the exported histories and grid cells and rejects deliberately damaged data sections. Relative addresses were replayed from a local file. Clipboard tests used a stub and a failure fallback, leaving the system clipboard alone.

Both languages were checked at widths of 320, 360, 390, 600, 820, 960, 1,024, 1,280 and 1,440 CSS pixels. An English chart button and the final axis label on the smallest screen initially overflowed. After correction, the width checks passed. Each order in the enlarged checkpoint view has a separate control at least 36 pixels wide and 48 pixels tall at 320 pixels. The keyboard checks covered the history grids, event controls, translated names and forced colors. The measured minimum contrast for tested grid and legend text was 4.65 to 1. These automated checks do not establish screen-reader behavior or full accessibility conformance.

The Windows launcher ran the summary, smoke check and separate 2,400-step educational example. An intentionally insufficient wall budget returned status 75 and invalid case addresses returned status 2 without a JSON payload. The demonstration generates no study observations. The launcher itself is unchanged. The checkout rule for this file preserves the LF bytes in the historical source archives.

## Rebuilding from the frozen inputs

The public build regenerated the CSVs, JSON, policy catalogue and page from the historical policies and sealed reductions. The 17 products totaled 6,987,469 bytes. Every byte matched a separate development build made with the same final code and assets. This checks reproducibility of the build. The direct-flight verifier and the endpoint check above test the arithmetic by different routes.

On the test machine the rebuild took 5,203 seconds across 1,090 guarded batches. The longest batch took 27.308 seconds and the recorded process peak was about 111 MiB. These timings depend on competing CPU and disk activity. The [file index](../report/retention_index.json) lists the digests of the other 16 files. The hash for the index itself is in `versions/032/manifest.json`.

## Full regression

Unfiltered Python 3.14.6 test discovery ran all 658 tests with no skips, errors, failures or expected failures. The first attempt put a guard around each entire test. An older integration test runs registration, interruption, resumption, sealing and scoring in one temporary directory. That test exceeded the outer time allowance and the attempt stopped. The second run started at the beginning with the same tests and checked boundaries within long workflows as well. It completed in 509 seconds with a longest guarded block of 35.242 seconds. The temporary fixtures are separate from the study inputs.

The Windows launcher returned the exact expected JSON for each of the 15 named examples. Five of them were also reconstructed by explicitly specifying the address. These checks included the early crossing, a lost pass that a coarser grid misses, the challenge panel and the negative student example. The readable command for SH18 student 5772897356 also resolved to the indexed local replay.

## Replay of the previous release

For 031, the restore tool first checked all 806 extracted source members against the original ZIP and manifest. The audit then loaded 78 modules from that extraction. Across all arms of the original studies it recovered 6,240 student records with 131,040 frames and 130,582,836 policy rows. The original 012 checks covered 2,215,200 final flights and 10,127,711 actions. These totals include arms outside the new primary comparison. The audit checked the records of the original training budget without running those training steps again.

The six-order replay matched all 52 original split records. The restored numerical analysis recovered the 031 point estimates, simultaneous intervals, signs and exposure checks. In particular, 201 again had the smallest SH contrast, +0.138619 points with 27 wins. The six-order endpoint in 032 uses a separate one-contrast percentile interval even though its point estimate equals the observed 210 gap.

Using the extracted web templates and policy inputs, the original report builder reproduced all 12 published 031 products byte for byte, including the offline page. Together they occupy 14,275,415 bytes. The report step reads the sealed supplementary series where required. Rebuilding the report alone does not resimulate each supplementary experiment. The [restore commands](retention-replay.md#clean-extractions) distinguish those stages.

## Offline checks on the distributed pages

Edge completed all 13 scenarios against the finished 032 HTML. The checks included keyboard navigation, both languages, the nine widths described above, replay after moving and renaming the file, deliberate corruption and exact downloads of 15 products plus the selected case in JSON and CSV. Chrome ran the same scenarios on the byte-identical development copy. Neither browser required network requests. Both use Chromium, so this is not a check of other browser engines.

Chrome also opened the original 031 page, played the paired flights, exercised the reduced-motion setting and reopened a renamed standalone copy. The original SH and SC examples and all ten original exports worked without companion files.
