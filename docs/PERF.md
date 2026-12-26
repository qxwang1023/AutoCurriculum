# Teacher cost and exact replay

[Timing plan](teacher-cost-plan.md) · [Fixed settings](../configs/teacher-cost.json) · [031 parameters](../configs/design/031.json) · [Summary](../runs/043/summary.json) · [Individual timings](../runs/043/checks/)

## What changed

031 uses recent training outcomes and a time prior. The [original implementation](../autocurriculum/multi/policy_clock.py) recomputes five scores, a normalization and five pairs of evidence at every draw. The [incremental implementation](../autocurriculum/multi/policy_cached.py) keeps one score per bucket. It recomputes the changed score after feedback and rebuilds all five when the prior changes. If an outgoing and incoming result agree, it advances the queue while reusing the immutable decision. Every teacher owns its own state.

The exploration floor, 64-lesson window, prior, arithmetic order and randomness are unchanged. There are no cached tasks, training scores from other students or evaluation inputs. The reference still backs runs 031, 040, 041 and 042. The experiment tables retain the wall times measured during training.

## What was checked

All 256 stored 031 histories were replayed. Together they describe 10,240,000 prior interactions. No new interaction was collected. All 1,846,358 decisions agreed on the complete probability vector, rule, evidence, bucket, revisit and training start. The stored decisions at all 5,376 snapshots agreed. The check included 191 censored final lessons, which produced no feedback. The new loop reused 1,051,997 decisions, or 56.98%.

In [unit tests](../tests/test_coach.py), both sides are compared for all 2,145 attainable pairs of win and observation counts on either side of the clock boundary. A small separate classroom also checks recorded actions, final truncation and Q values against the reference.

## What the timing means

On this Windows CPU with CPython 3.14.6, each D history was run six times per implementation after one untimed warm-up each. Order alternated. Only recorded training histories from 031 entered these timings. Each pass starts a fresh teacher with the same random streams and runs through the lessons of a full 40,000-step history.

|Measurement across 24 histories|Observed|
|---|---:|
|Median reference time per history|55.77 ms|
|Median incremental time per history|24.66 ms|
|Median paired reduction|56.16%|
|Middle half of reductions|54.87% to 57.71%|
|Full range of reductions|51.66% to 58.88%|
|Faster histories|24 of 24|

The reduction is calculated within each timing pair. Each history contributes one median, with equal weight across histories. This explains why subtracting the two time medians gives a slightly different percentage. Both performance thresholds passed. Disk reads, drawing the page, physics and learning are excluded. The figures measure the teacher loop alone. They do not estimate overall training acceleration, and timings on other devices may differ.

## Reproduce

From the project root, inspect one real training lesson or verify all histories.

```sh
python run.py coach --step 8000
python run.py coach --run 031 --job D01-1178781-a031 --step 1
python tools/teacher_cost.py --minutes 10
python tools/teacher_cost.py --repeat --minutes 10
```

The first two commands trace a specific training decision and verify the whole log. The third checks the archived evidence and replays every decision. The fourth also measures the 24 D histories again and prints separate local timings without writing new records.

Use this class in a new classroom by taking a copy of the 031 recipe. Use the original configuration for historical reproduction.

```python
from autocurriculum.codec import ROOT, read_json
from autocurriculum.multi.policy_cached import Policy

recipe = read_json(ROOT / "configs/design/031.json")["recipe"]
teacher = Policy([1, 1, 1, 1, 1], recipe)
first = teacher.plan(0, 40_000)
teacher.record_lesson(2, 0, (1, 0, 5), "0", True)
second = teacher.plan(1, 40_000)
assert first.evidence[2] == (0, 0)
assert second.evidence[2] == (1, 1)
```

The teaching engine also accepts `dict(recipe, family="cached")` for a fresh in-memory training session. Its example is exercised in the [classroom test](../tests/test_coach.py). Register new scientific comparisons separately. Never replace the historical method inside an existing run.

The archival writer is `python tools/teacher_cost.py --measure --minutes 10 --resume`. It pins the runtime, source hashes and roster in the [registry](../runs/043/config.json). Each completed history commits its own digest and ordered pairs of nanoseconds, reference first in storage regardless of execution order. The initial run paused after two records and resumed with 254 new ones. A complete summary prevents replacing missing evidence. If a record is damaged, restore it from the archive.

## Optional projection for teacher 106

[Measurement plan](bridge-cost-plan.md) · [Identity and ordered roster](../runs/124/manifest.json) · [Saved timings](../runs/124/summary.json) · [Replay checks](../tests/test_bridge_cost.py)

The registered 106 implementation remains the reference for R and Z. It needs full action counts and its transition graph during early review. From the first lesson starting at or after step 8,000, the only counts that affect the priority are coasts. The optional [projected rule](../autocurriculum/feedback/rule_projected.py) replaces that history with a shared mutable counter per known row. It attaches each known launch ID to its counter. It still counts intermediate coasts, including ones observed **before** the corresponding launch ID becomes familiar. Unknown IDs remain unknown. The menu is sampled in full even when the first candidate is unseen.

All 2,183,264 draws across 288 R training histories agreed exactly, including 6,048 checkpoints, 246 censored final flights and 1,192,561 actual proposal changes. Final random states, ID associations and row counts matched. This check replayed saved training actions without taking extra environment steps. The first eight records remained byte-identical after resuming the measurement.

|Local teacher loop|Reference|Projection|
|---|---:|---:|
|Median over 36 per-history medians, ms|92.75|68.22|

The median paired time reduction was **26.29%**, with a middle half of 24.82% to 27.81% and a range from 16.84% to 35.54%. All 36 histories were faster, above the registered requirement of 32 and a 10% median reduction. With reference first, the median reduction was 27.67%. With projection first, it was 25.09%. Each history used one warm-up pair and six measured pairs. These numbers exclude the student and the physics. They need not match the embedded teacher timers in R and Z, which bracket individual calls during training. End-to-end speedup remains unmeasured.

For a fresh in-memory classroom, construct the two supported arms from the 121 configuration. Select the second one only for a new run. The registered configuration remains unchanged.

```python
from autocurriculum.bridge_cost import arms
from autocurriculum.codec import ROOT, read_json
from autocurriculum.feedback.classroom import Classroom

cfg = read_json(ROOT / "runs/121/config.json")
reference, projected = arms(cfg)
pool = read_json(ROOT / "runs/082/R01/train.json")
teacher = Classroom(cfg, projected, tuple(map(len, pool)), cfg["splits"]["R01"][0])
spent, bucket, index, reason, probability, evidence = teacher.draw(0)
```

Pass only the completed lesson to `teacher.observe` before the next draw. Use the same clock and advance it by all paid steps. A classroom moves forward in time. Construct a fresh one when starting another student.

```sh
python tools/bridge_cost.py --summary
python tools/bridge_cost.py --minutes 10
python tools/bridge_cost.py --repeat --minutes 10
```

The default command rechecks all live decisions. The last one also measures fresh timing pairs without saving them. The write-once archive used `python tools/bridge_cost.py --measure --resume --minutes 10`. It rejects a changed history or source and does not overwrite timing evidence. A failed comparison must be investigated before using the projection.
