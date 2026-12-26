# Reproducing the feedback and fuel study

[Design](support-protocol.md) · [Development](support-development.md) · [Records](support-records.md) · [Independent checks](support-checks.md) · [Time and errors](support-diagnostics.md)

## From a complete checkout

Use one terminal at the project root. All science uses the Python standard library. The measurements in this series were made with CPython 3.14.6 on Windows. To check byte commitments, use the same Python version and the supplied data. No installs, background services or internet access are needed. On Windows, `run.cmd` can run the same entry points if `python` is a launcher placeholder.

```sh
python run.py demo
python run.py smoke
python -m unittest discover -s tests
python run.py support report --minutes 25
python tools/support_crosscheck.py
python tools/support_viewcheck.py
python tools/support_origins.py
python tools/sync_support.py
```

The dedicated report command reads both complete scoring indices, training locks, attribution and timing records when present. It checks the development rankings as well. It does not call a student, teacher, simulator or optimal-action routine. The independent recount decodes each recorded action set and the raw windows and checks the 20 paired estimates. The viewer audit connects the two summary files, embedded replay pointers, error and support tables and archived observations. The origins check independently intersects each launch row with its actual training pool, then verifies the assigned and in-flight counts. The documentation tool fails if the measured sections no longer agree with the source.

`python run.py report --minutes 65` rebuilds the original experiment and the subsequent studies in order. The same wall clock applies across the studies. If interrupted, repeat from the named study as shown in the terminal, for example `python run.py report --from-study support --minutes 25`. The original `report/index.html` remains intact. The SH and SC page is `report/support.html`. It works offline and may be opened directly. Optional browser tests use an existing Node, Playwright and Chrome or Edge installation.

```sh
node tools/check_support.js --replay-only
node tools/check_support.js --charts-only
node tools/check_support.js --examples-only
node tools/check_support.js --links-only
```

Add `--edge` to check Edge where installed. Each scope closes its browser before returning. For example `--replay-only` compares the instrument readings and downloaded states with saved action sets. The two browsers use the same Chromium engine.

## Two short reconstructions

```sh
python run.py support replay 1142 --batch SH01-5724387490-5512733657
python run.py support replay 1143 --batch SC01-5624029235-6150080300
python run.py support export 1142 --method live --member A --file exports/support-first-live.json
python run.py support replay-course 1142 --file exports/support-first-live.json
```

The first two commands retrace actual training in the reference implementation, matching 16 and 10 recorded students respectively. For the last two commands, a live donor supplies a fixed sequence of training indices. The disconnected replay consumes those indices in order with the original student seed. The table and trajectory commitments must match. To examine a transferred student, use `--method peer --member B` in the export and choose a different filename under `exports/` for both calls. The subsequent replay needs only the file and run number.

## Sequence of the recorded studies

Use the archived run directories to verify the existing result. The following is the original build order. It also documents the recovery commands in a partial working copy. A completed study cannot be re-enrolled by invoking a continuation command. The [earlier training data](../runs/1001/lock.json), [reference design](../runs/1042/config.json) and preceding assignment inventories are required.

1. Run `python run.py support register` before any student. It reproduces the random lists and checks the commitments, including earlier studies. Verify the registration locally before fitting.
2. For each development run, first bind the proposed configuration with `python run.py support prepare ID`, then run `python run.py support develop ID --resume --minutes 20`. Use 1101 first. The [fuel fitter and teacher experiments](support-development.md) document 1102–1109 and 1120–1127. The development command seals and summarizes the run once all expected batches are present.
3. Freeze each shortlist with `python run.py support shortlist 1140` or `1141` before using SF or ST. Use `prepare` and `develop` as above on each validation run, then `python run.py support select 1140` or `1141`. A new ranking is never calculated from SH or SC.
4. Bind both selected designs using `python run.py support prepare 1142` and `python run.py support prepare 1143`. Preserve both manifests, the scoring code and the inference procedure before training.
5. Continue with `python run.py support train 1142 --resume --minutes 25`. Repeat as needed, then use the same command on 1143. Each command respects its time limit. It can also accept `--max-batches 1` to add just one unfinished pair. Only new receipts count toward that limit. Compare the reference reconstruction using the commands above.
6. Run `python run.py support lock 1142` and `python run.py support lock 1143` after every training receipt is present. Extract the fixed [teaching examples](support-checks.md) using `python run.py support explain 1142` and the corresponding 1143 command. Use the `prepare` command for each of the three training audits. These bind the [timing sample](support-cost-protocol.md), [update decomposition](support-credit.md) and [partner histories](support-history.md). Preserve and commit **both** full training locks before starting either scoring pass.
7. Only in the original unscored sequence, run `python run.py support score 1142 --minutes 40` and the corresponding 1143 command. A resumed scoring pass checks and keeps existing complete batches. No interim inference is performed. Save both complete score indices before reading a comparison.
8. The three optional analyses reproduce training histories with no evaluation input. The price of a candidate under a different history, per-fuel contributions and wall times are descriptive. None changes the planned comparisons. Run the `check` commands on a completed archive, then rebuild and audit the reports using the first command block.

### Training audits

Before scoring, in the original build only, bind each sample to its source.

```sh
python tools/support_speed.py prepare
python tools/support_credit.py prepare
python tools/support_history.py prepare
```

After saving both score indices, reproduce only the original training records selected in those manifests. Each script supports `--max-batches 1` for a short continuation. All process their batches serially. The elapsed time, file and space checks are the same as in the main study.

The original attribution writer stopped at the 1145 capacity guard. The [storage addendum](support-continuation.md) explains the second volume, 1147. In the original sequence only, switch commands at the capacity stop. On a complete checkout **skip the run and prepare lines**. Run the three checks below. The continuation check verifies both volumes.

```sh
python tools/support_credit.py run --resume --minutes 25
# After the first volume reaches its capacity
python tools/support_continuation.py prepare
python tools/support_continuation.py run --resume --minutes 20
python tools/support_history.py run --resume --minutes 20
python tools/support_speed.py run --resume --minutes 15
python tools/support_continuation.py check
python tools/support_history.py check
python tools/support_speed.py check
```

## Recovery and scope

- Store local progress in its numbered run. A manifest pins the ordered enrollment, code and inputs. A batch contains one adjacent student pair, across all arms. Each raw file and receipt is written atomically. A missing receipt after an interruption requires reproducing the same raw bytes before recording timing. A frozen study rejects missing or altered records.
- The stop file is `STOP_REQUESTED` at the root. Project commands check for it between small batches and leave it untouched. The elapsed-time, memory and storage guards remain active. One job uses one CPU thread. No other job should write training or report files concurrently.
- The checkpoint budget is measured in paid interactions. Audit reconstruction, browser tests and implementation timings do not enter a student's training. The teacher always uses the original lessons from completed episodes. Verification cannot update a model in a sealed study.
- A source snapshot restores code, documentation, tests and configuration. The run and report files are indexed by digest and reused from the checkout. Copying a source ZIP alone does not include the measured histories. The complete checkout is required for a data audit.
