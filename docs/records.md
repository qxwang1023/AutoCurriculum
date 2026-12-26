# Reproducing the single-partition measurements

[English guide](../README.md) · [中文使用说明](../README.zh-CN.md) · [Study design](protocol.md) · [Recorded outcomes](../report/summary.json)

This page covers the first study through 007 and runs 001–012. The [independent partition guide](multisplit-records.md) covers the additional runs. The two studies use separate training and score archives.

Python 3.10 or later and its standard library are enough. Run commands at the project root. On Windows the prefix `python run.py` can be replaced with `.\run.cmd`. No network request, download or local server is needed. The data describe a synthetic classroom with discrete physics. There are no real flight logs.

## Inspect the existing results

Open [the local page](../report/index.html) for a visual check. For an independent numerical check, use the complete checkout including `runs/` and `report/`.

```sh
python -m unittest discover -v
python run.py experiment --minutes 20 --resume
python run.py audit --run 009
python run.py audit --run 010
python run.py report --original-only
python tools/verify.py
```

The experiment command defaults to 009. An intact copy reuses all 320 batches. Auditing reads the saved actions, reconstructs the teachers' choices and checks the matched onset tables. Reporting reads committed score vectors, retraces examples from **training** starts and rebuilds CSV, JSON and HTML. It does not score held-out starts again. Verification checks all training receipts, evaluates the arithmetic of stored endpoint action strings, and independently reconstructs metrics and paired intervals. It also checks the two result tables in the guides and their relative links.

For a representative cross-version check, the first seed of each configuration was retrained using its milestone source, including every method and condition. Across 54 batches the learning digests, teacher decisions and development score vectors matched. Runs 002–003 used source 002, runs 004–005 used 003, runs 006–008 used 004, runs 009–010 used 005, and runs 011–012 used 006. This check did not load a held-out score for training.

## Find an experiment

The identifiers below refer to recorded runs, independent of the source snapshot numbers. Each batch contains one seed, one method and one condition. Only 009 and 010 have a held-out score archive. Use `python run.py analyze --run 003` for a development summary.

|Run|Input|Batches|Purpose|
|---|---|---:|---|
|[001](../runs/001/example.json)|`run.py demo`|1 example|2,400 steps, per-task development count|
|[002](../runs/002/recovery.json)|[pilot](../configs/pilot.json)|8|4,000 steps, interrupted and uninterrupted execution|
|003|[development](../configs/development.json)|32|Four baselines|
|004|[preview](../configs/preview.json)|8|Mix early exposure into the rolling gate|
|005|[ablation](../configs/ablation.json)|32|Compare individual scoring terms and task weighting|
|006|[encoding](../configs/encoding.json)|32|Share fuel states with the same legal actions|
|007|[partial](../configs/partial.json)|32|Separate the three lowest fuel values|
|008|[deficit](../configs/deficit.json)|8|Weight persistent errors|
|[009](../runs/009/manifest.json)|[study](../configs/study.json)|320|Ten teachers, regular and forced, 16 paired seeds|
|[010](../runs/010/manifest.json)|[sensitivity](../configs/sensitivity.json)|64|Partial sharing, four teachers, same seeds|
|011|[stress-width](../configs/stress-width.json)|32|Exploratory hard block with the original bins|
|[012](../runs/012/comparison.json)|[stress-legal](../configs/stress-legal.json)|32|Exploratory hard block with strong sharing|

Runs 003 through 012 use 40,000 training interactions per batch. [Development](development.md) explains the decisions before the lock. The [stress check](stress.md) uses only development probes and has a separate status. Rebuild that check with `python tools/stress.py` in the complete checkout.

## Train an independent copy

Use an empty working directory containing the extracted source snapshot, or a separate checkout with unused IDs. The commands below write new data in 101 and 102 and regenerate the contents of `report/` there. Complete both locks before the first score. Preserve the original [pre-registration](protocol.md) and its committed studies. A replication of a known result is not an independent blind test.

```sh
python run.py experiment --run 101 --config configs/study.json --minutes 20 --resume
python run.py experiment --run 102 --config configs/sensitivity.json --minutes 20 --resume
python run.py audit --run 101
python run.py audit --run 102
python run.py lock --run 101
python run.py lock --run 102
python run.py score --run 101
python run.py score --run 102
python run.py report --run 101 --sensitivity 102
```

For a quick check use `python run.py experiment --run 100 --config configs/pilot.json --minutes 1 --max-batches 1 --resume` followed by `python run.py experiment --run 100 --minutes 1 --resume`. The second call reads the saved configuration. Run `python run.py analyze --run 100` once it finishes.

- One process handles one job at a time. The runner checks for `STOP_REQUESTED`, time and resource limits between jobs. Remove the stop file when ready to proceed. Repeat the same experiment command with `--resume` after a pause. Repeat audit, lock, score or report commands unchanged. Scores already committed in a partial archive are checked and reused.
- A run ID identifies the ordered configuration, training source hashes and four data pools. Invalid committed checksums stop the command. Use a new ID for changed code or inputs. Old runs use the training versions that created them. The current reader understands both Q table formats.
- The report command verifies both frozen studies and stages the full set of outputs before publication. A stop request during preparation leaves the previous reports in place. Each replacement is atomic, with HTML last. If the machine loses power between replacements, repeat the report command to refresh the whole set.
- Compare per-job `learning` digests for identical trajectories and snapshots, then compare the score bits. New machine timings, dates, IDs and archive metadata can differ. The exploratory panel requires the historical runs 003, 006, 011 and 012 with primary run 009. The independent pair above reproduces the registered comparisons without that panel.

## Read one student's evidence

For progress at seed 503, follow the key `base-progress-503` in [run 009](../runs/009/). Replace `base` with `shock` for the matched intervention. All compressed records are UTF-8 JSON in gzip. Array indices in the logs start at zero. The display calls bucket zero B1.

|Location inside a run|Contents and order|
|---|---|
|`config.json`, `manifest.json`|Parameters, planned jobs, source and pool hashes, five counts for each pool|
|`inputs/*.json`|Five lists of (height, velocity, fuel) triples. Preserve the stored order of launches in each list.|
|`raw/<key>.json.gz`|Each training record holds bucket, index in its training list, thrust string and outcome. Each digit is one interaction. A blank outcome marks an unfinished lesson at a cut.|
|`raw` snapshots|Clock and label, with Q rows or lossless deltas. Each key is height, velocity and encoded fuel. Three values correspond to thrust 0, 1 and 2. Apply the legal mask to the actual fuel.|
|`raw` decisions|Most recent selection at each snapshot, or null at initialization. Entries give the lesson start step, bucket, task index, rule, bucket probability and rule-specific evidence. For progress the pairs count earlier and recent successes.|
|`dev/<key>.json.gz`|One record per checkpoint. Each of five strings contains one success bit per stored development start.|
|`receipts/<key>.json`|Commit marker written last. Hashes bind the compressed files and the decoded learning history. Training time includes the teacher. Batch seconds also include development scoring and serialization up to the receipt.|
|`audit.json`|Verified transition and episode totals, forced-order hashes, matching onset Q digests where applicable and resource measurements|
|`lock.json`|Frozen sources, protocol, configuration, input and job hashes bound to a digest before held-out scoring|
|`sealed/<key>.json.gz`|Saved `results.curve` bits in held-out pool order. Regular endpoints also include `traces` with action strings in the same order and a separate `results.shift` for the height shift.|
|`scores.json`|One hash per sealed result and the lock digest. The index appears after all jobs finish.|

For the compact `delta16-f64-le` format, decode each Base64 payload in chronological order. Each 10-byte little-endian record holds an unsigned 16-bit index and the replacement binary64 value. Integer division by three identifies the row of `q_keys`. The remainder identifies thrust. Earlier cells persist. The included reader reconstructs either format.

```python
from pathlib import Path
from autocurriculum.codec import read_json
from autocurriculum.snapshots import read_raw

run = Path("runs/009")
key = "base-progress-503"
student = read_raw(run / "raw" / (key + ".json.gz"))
pool = read_json(run / "inputs" / "train.json")
b, i, commands, outcome = student["records"][0]
print(pool[b][i], commands, outcome)
print([frame["step"] for frame in student["snapshots"]])
```

## Read the reconstructed tables

CSV files use UTF-8 with a byte-order mark. Keep run identifiers as text. Success rates, areas and differences are fractions. Multiply a rate difference by 100 to get percentage points. Each student is one training replicate. Reported error bars and paired intervals do not estimate variation across task splits.

- [seeds.csv](../report/seeds.csv) has one row per regular student. `train_success` and `length` use completed training lessons. `dev_end` and `dev_auc` use development data. `auc`, `end`, `b5`, `worst`, `forget` and `peak_drop` use the held-out set. `forget` averages separate bucket drops and `peak_drop` uses the peak of the macro curve. `overlap` counts distinct held-out triples encountered before a noninitial training action. `shift` uses the higher launches.
- [curves.csv](../report/curves.csv) has all 21 regular measurements. [sampling.csv](../report/sampling.csv) counts lessons by their start clock. Divide by the row sum for proportions. The displayed mean first normalizes each student's counts.
- [paired.csv](../report/paired.csv) uses left minus right. A sensitivity row subtracts the original representation from partial sharing for that teacher. `wins` counts positive differences even for metrics where smaller values are preferable.
- [paired_areas.csv](../report/paired_areas.csv) gives an exploratory breakdown for every pair. The mean of its five bucket differences recovers that seed's registered area difference. `mean_without_seed` is the average difference over the other 15 seeds. Its range describes sensitivity to one observation. The paired confidence intervals always use all 16 seeds.
- [intervention.csv](../report/intervention.csv) records pre and post B1 rates, the signed drop, forced steps, recovery and normalized positive loss area. `easy_end` is measured 6,000 steps after release. [recovery.csv](../report/recovery.csv) includes offset zero. Empty attainment and recovery times stay empty. Their restricted versions charge the full observation window.
- [summary.json](../report/summary.json) includes the underlying seed series, aggregate rows, failure selection and contrasts. [diagnostics.json](../report/diagnostics.json) links the failure to state aggregation, examines overlap and stores the exploratory intervention separately.

## Restore a numbered snapshot

`python tools/package.py 007 --check-report` verifies the archive, every listed source member, the shared run files and the regenerated report against the release hashes. Add `--restore` to extract it once to the unused directory `.work/restore-007`. Another option is to unpack `source.zip` from a [numbered directory](../versions/) into a fresh directory, then make the indexed [runs](../runs/) available there under the same relative paths. Each `manifest.json` lists the hashes. Generated reports can be recreated from those inputs. The source archive alone supports demo, smoke, tests and fresh training.

For a browser check, optional `node tools/check_browser.js` uses a locally installed Playwright and Chromium. On Windows use `--edge` to test Edge. Set `AC_BROWSER` to choose a local browser executable. The project never needs a browser driver for training, reporting or viewing the HTML.
