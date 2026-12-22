# AutoCurriculum

[简体中文](README.zh-CN.md) · [Interactive report](report/index.html?lang=en) · [Paired results](report/paired.csv) · [Registered protocol](docs/protocol.md)

Can a teacher that watches a student's training outcomes choose better landing problems than a uniform sampler or a fixed sequence, given the same number of interactions?

**The progress teacher learned faster than the fixed sequence. It did not beat uniform sampling.** Use bucket-uniform sampling for fast learning in this benchmark. Keep the fixed schedule when a simple staged course is the priority. The end scores of progress and either baseline cannot be distinguished confidently.

[![A real checkpoint flight at step five, with telemetry, lesson history and early and late policies](docs/flight-en.png)](report/index.html?lang=en)

## Open the lab

Download the project and open [report/index.html](report/index.html) locally. The page includes its scripts, data and vector graphics. Switch to English with the **EN** button. There is no server or external font. Playback starts once unless reduced motion is enabled.

For an offline example, use Python 3.10 or newer with the standard library. On Windows, `.\run.cmd demo` also looks for a local virtual environment or Anaconda before falling back to the Python launcher.

```sh
python run.py demo
python run.py smoke
python -m unittest discover -v
python run.py experiment --minutes 20 --resume
python run.py report
```

The demo trains for 2,400 steps. From height 4, velocity −1 and fuel 9, it applies thrust 1, 0, 2 and lands at −1 with 6 fuel left. Its small development count is per task. The benchmark weights buckets equally.

Try the [low-fuel replay](report/index.html?lang=en&task=low&teacher=progress&seed=503&step=6000). The same student lands at training step 2,000, crashes at 6,000 and lands again at 40,000. Use the checkpoint slider or the early and late buttons. The flight controls move through individual actions. Focus the scene for Space and the arrow keys. The recorded lesson includes exploration. The checkpoint replay uses the saved greedy policy. The reason panel reconstructs the last completed draw of that exact training start before the selected checkpoint.

## What the measurements show

<!-- measured-begin -->
Each of 16 paired seeds trained a separate student per teacher for 40,000 interactions. Training includes exploratory actions. The other columns use 355 held-out starts and equal bucket weights. Values after ± are sample standard deviations across seeds.

|Teacher|Train %|Area|End %|B5 %|Worst %|Drop, pp|To 80%|
|---|---:|---:|---:|---:|---:|---:|---:|
|Uniform buckets|48.56|**0.8714 ± 0.0089**|96.52 ± 1.36|84.46|84.41|0.44|10,625|
|Fixed|46.50|0.7440 ± 0.0119|95.46 ± 1.44|79.11|79.11|0.39|22,500|
|Rolling|49.28|0.6950 ± 0.0167|94.96 ± 1.85|80.18|80.18|0.32|30,250|
|Progress|48.46|0.8628 ± 0.0163|96.04 ± 2.40|84.29|84.23|0.55|11,250|
|Rolling + preview|49.15|0.7796 ± 0.0131|94.81 ± 2.23|81.07|81.07|0.74|19,250|
|Progress + errors|47.64|0.8689 ± 0.0143|96.55 ± 1.07|85.36|85.36|0.54|11,000|
|Gain only|48.60|0.8639 ± 0.0133|95.61 ± 1.53|80.18|80.18|0.81|10,625|
|Mid-range|48.14|0.8570 ± 0.0116|95.59 ± 1.15|81.43|81.43|0.38|10,750|
|No uniform review|48.59|0.8697 ± 0.0147|**96.57 ± 0.83**|84.82|84.82|0.18|10,875|
|Uniform tasks|51.51|0.8568 ± 0.0121|95.10 ± 0.90|78.93|78.93|0.55|11,000|

**Uniform buckets** had the largest mean area. **No uniform review** had the highest end mean. **Gain only** showed the largest mean peak-to-end bucket drop. These are descriptive ranks. All 160 main students reached the goal.

The primary comparison uses paired 95% bootstrap intervals. End differences are in percentage points.

|Difference|Area|End, pp|
|---|---:|---:|
|Progress − Uniform buckets|−0.0086 [−0.0169, −0.0003]|−0.48 [−1.85, +0.75]|
|Progress − Fixed|+0.1188 [+0.1082, +0.1288]|+0.58 [−0.94, +1.98]|
|Rolling + preview − Rolling|+0.0846 [+0.0737, +0.0959]|−0.15 [−1.30, +0.97]|

**Exploratory breakdown.** Progress had higher area than bucket-uniform on 7 of 16 seeds. Leaving out one pair at a time gave means from −0.0101 to −0.0064. B4 and B5 accounted for 81.2% of the overall area gap under equal weighting. This describes where the gap appeared. All pairs remain in the study.

Rolling first sampled the fuel-tight bucket at step 28,451 on average. A 20% preview mixture moved that to 156 and improved area on 16/16 seeds. Its end advantage remains unresolved.

**Representation sensitivity.** With partial pooling, uniform sampling reached area 0.9384 and end success 98.57%. The paired area change was +0.0671 [+0.0625, +0.0717]. On the most frequently failed original start `(4, 1, 2)`, the four core teachers pooled across seeds went from 0/64 to 63/64 successful landings.

**Higher launches.** In the bucket-uniform group, an average of 314.1 of the 355 held-out triples appeared as intermediate training states. At heights 17–20, success dropped to 77.90%. Partial sharing scored 80.42% on those launches, a paired change of +2.51 [+0.90, +4.26] percentage points.

**Intervention.** Immediate B1 declines occurred in 0/160 matched hard blocks. In a separate exploratory check on development probes, pooling all fuel levels ≥2 produced 23/32 declines, a mean drop of 7.77 points, and 4 unconfirmed recoveries by step 6,000 after release.
<!-- measured-end -->

[Per-seed scores](report/seeds.csv) · [Learning curves](report/curves.csv) · [Lesson counts](report/sampling.csv) · [Bucket differences](report/paired_areas.csv) · [Recovery](report/recovery.csv) · [Diagnostics](report/diagnostics.json)

Open [Training](report/index.html?lang=en#learning) and expand the area differences below the table. Select a seed to see its five bucket differences. Under **Partial sharing**, the first comparison shows how changing the fuel encoder affects the same teacher.

The hard block used 256 matching B5 starts from step 20,000 in a separate run. The regular and intervention Q tables match exactly at onset. B1 is checked every 500 steps after release. Two consecutive readings at or above the pre-block rate confirm recovery. When accuracy never fell, the 500-step minimum measures retention. The [exploratory follow-up](docs/stress.md) uses a different encoder from partial sharing.

## The landing problem

The integer state is `(height, velocity, fuel)`. Up is positive. Choose any integer thrust in `0..min(2, fuel)`. Spend that much fuel, update velocity with `v' = v + a − 1`, then height with `h' = h + v'`. A first crossing of ground ends the flight and clips height to zero. Velocity ≥ −1 earns +1. Faster impact, exceeding height 40 or timing out at 24 steps earns −1. Contact is checked before timeout. All other rewards are zero. These are teaching units, unsuitable for flight control.

A cached finite-horizon search computes the least feasible fuel for task generation. It never supplies an action, value or demonstration to the student. The grid spans heights 1–16, velocities −4 through +1 and fuel 0–24. There are 1,782 feasible starts among 2,400. The margin is fuel minus the required minimum. The original boundaries remain fixed. Within each type, the split uses seed 36209.

|Type|Margin|Train|Development|Held out|
|---|---:|---:|---:|---:|
|B1|≥14|322|107|107|
|B2|9–13|267|89|89|
|B3|5–8|214|71|71|
|B4|2–4|161|53|53|
|B5|0–1|108|35|35|

The margin types were not strictly ordered by [development success](docs/development.md). B5 is fuel-tight. The worst column takes the lowest final bucket rate within each seed. The three initial-state lists are disjoint. Some held-out triples occur during training flights. Claims apply to **unseen initial conditions**. A separate height shift evaluates 415 feasible starts at heights 17–20 using the same physics.

Examples in the page include [hard braking](report/index.html?lang=en&task=brake) from `(6, −4, 6)`, [low fuel](report/index.html?lang=en&task=low) from `(9, −1, 6)` and [gentle descent](report/index.html?lang=en&task=gentle) from `(9, −1, 20)`. The opening flight uses `(16, +1, 12)`.

## Student and teachers

All methods use a fresh tabular Q learner per seed and condition. The original state key keeps exact height and velocity, plus `min(6, fuel // 3)`. It omits time remaining. Two fuel levels may thus share a value despite different legal actions or chances of success. The mask always uses actual fuel. Partial sharing separates 0, 1 and 2, keeps 3–5 and 6–8, and pools ≥9.

Q values start at zero. Learning rate is 0.18 and discount is 0.97. Exploration decreases linearly from 0.80 to 0.05 on the environment-step clock. Greedy ties conserve fuel. Terminal targets never bootstrap. A budget cut still uses the observed transition, but the incomplete lesson does not enter teacher success windows. No reward shaping or teacher probes are used.

- **Uniform** gives each bucket probability 1/5. The task-uniform control weights buckets by training pool size. Both draw uniformly inside a bucket.
- **Fixed** uses five equal step ranges, deciding at episode start. **Rolling** promotes at 75% and retreats at 35% over 24 completed lessons in the active bucket. Its window resets on a move. **Preview** mixes 20% uniform draws into rolling. Off-bucket lessons teach the student without changing the gate.
- **Progress** rotates through 24 lessons per bucket, then draws uniformly until every bucket has two non-overlapping 24-lesson windows. With success change `d = recent − earlier`, weights are `0.02 + max(d,0) + 0.8 max(−d,0)`. Normalize and mix 10% uniform review. The minimum probability is then 2% per bucket.
- **Gain only** removes the negative-change term. **Mid-range** replaces the positive-gain statistic with `4p(1−p)` for recent success `p`. **No uniform review** removes only the 10% mixture. **Progress + errors** adds `0.5(1−p)` to the original score. The [development log](docs/development.md) retains negative results.

Each seed gives independent RNG streams to the student, the teacher, each bucket's task draws and the controlled block. Evaluation is deterministic and consumes no training randomness. Checks occur at step 0 and every 2,000 steps. Area integrates the equal-bucket success curve by trapezoids and divides by the budget. Forgetting averages the drop from each bucket's historical peak to its current rate. The target requires three consecutive macro rates ≥80%. The confirmation step is reported, and unconfirmed runs count as 40,000. Intervals use 5,000 resamples of **paired training seeds** and one fixed task split. Secondary rankings are descriptive.

## Add a teacher

Add the following to [autocurriculum/teachers.py](autocurriculum/teachers.py) after the registry. Decisions depend only on past completed training outcomes and the clock.

```python
class AdvanceOnWin(Teacher):
    def __init__(self, sizes, options):
        super().__init__(sizes, options)
        self.current = 0

    def plan(self, step, budget):
        return Decision(one_hot(self.current, self.n), "advance_win")

    def record(self, bucket, won):
        if won:
            self.current = (bucket + 1) % self.n


REGISTRY["advance_win"] = AdvanceOnWin
```

Copy [configs/pilot.json](configs/pilot.json) to `configs/custom.json` and append `"advance_win"` to `methods`. Try this in a separate copy with a new run ID. The development summary supports custom teachers. Rebuilding the registered interactive report checks that the original training source still matches the lock.

```sh
python run.py experiment --run 103 --config configs/custom.json --minutes 5 --resume
python run.py analyze --run 103
```

## Reproduction and limits

The checked-in studies are complete. Resume verifies and reuses committed work. To train from scratch, use the [run recipes and data dictionary](docs/records.md). The [lock](runs/009/lock.json) precedes [offline scoring](runs/009/scores.json). Rebuilding the report reads saved bits and actions. It never repeats held-out rollouts.

```sh
python run.py export --run 009 --job base-progress-503 --file exports/progress.json
python run.py replay --run 009 --file exports/progress.json
python run.py audit --run 009
python tools/sync_readmes.py
```

Exports preserve the ordered tasks. Replay bypasses teacher selection, uses the same student seed and checks every action, outcome and lossless Q snapshot. Choose a fresh export filename. The batch runner uses one CPU thread, atomic files and a process lock. Create an empty `STOP_REQUESTED` file at project root to pause between batches. The runner leaves it in place. After removing it, repeat the same command with `--resume`.

The data are entirely synthetic. A deterministic, one-dimensional toy cannot represent lateral control, stochastic sensors or real vehicles. The [MIT license](LICENSE) covers the project. See [changes](CHANGELOG.md) and [numbered snapshots](versions/).
