# What fuel levels contributed to a preferred action?

[Plan](../configs/support-credit.json) · [Stress design](support-protocol.md) · [Training evidence](support-records.md)

This is a descriptive reconstruction of enrolled **training** records, defined before scoring either confirmation panel. The primary outcomes, preselected cases, thresholds, students, policies and comparison families stay fixed. No test launch or score enters the reconstruction. It is optional if fewer than 285,000 bytes remain for it within the four-digit series allowance.

## All paired students, both launches

Use every SC student in the five enrolled methods, 480 training runs. At heights 14 and 15, speed −4 and reserve 8, check each of the three legal first actions. Those two starts are withheld together. A training flight can still visit either state on the way down. Even if that never happens, another fuel level can occupy the same row. The statistic separates evidence from each physical reserve without changing a grouping.

Regenerate each training record on the same training list, with the same empty table, seeds and teacher. The normal commitment must match the original training receipt, including the action sequence and numerical checkpoints. A separate reader folds the logged transitions into a second empty table using the independent address decoder. Its full precision table must agree at **all 21** scheduled times. Include the last partial episode. It consumes real actions, with the usual bootstrap on a final nonterminal step.

## Can the exact state occur in flight?

The two withheld descents require a long detour. If a state at height H with speed −4 occurs after n earlier moves, then the speed on move i cannot exceed either `1 + i` or `−4 + n − i`. The first bound uses the highest initial speed and the largest acceleration. The second works back from the final speed using the largest possible downward acceleration. Summing the stronger bound at each step gives

```text
H ≤ 16 + sum of min(1 + i, −4 + n − i) for i = 1 to n
```

|Earlier moves|1|2|3|4|5|6|7|8|9|10|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Upper bound on H|12|9|7|6|6|7|9|11|14|17|

An in-flight visit requires at least nine moves for height 14 and ten for height 15. Also, the last four vertical speeds can be at most −1, −2, −3 and −4. The flight must have risen to at least H + 10 before encountering the state, well above all initial heights. These are constraints on any training flight, independent of the policy and fuel grouping. An [independent enumeration](../tests/test_support_approach.py) checks all thrust strings of lengths one through ten against the height bound. This does not imply the student ever flew a particular prefix.

The [entry check](../autocurriculum/support/approach.py) records how many updates occurred at the first move of an assigned flight. For all other updates it records the minimum number of prior moves and the minimum peak altitude before acting, separately within each actual reserve and action. Those two minima may come from different flights. They are empty when all updates were at launch. The same classification is exported at the student-row level. An assigned first move with fuel 8 at either target would invalidate this check. A different reserve in the same row can supply a first move with no detour.

## Accounting identity

For each action in one student row, keep its updates in time order. With learning rate α = 0.18, start at Q = 0. For update i the observed target is terminal reward, or 0.97 times the best legal value on the next row immediately before that update. If the action has n updates, update i has final weight

```text
weight_i = α × (1 − α)^(n − i)
Q_final  = sum_i weight_i × target_i
```

Here i runs from 1 to n. Updates to other actions have no effect on that exponent. Group the sum by the fuel actually observed **before** the action. Track the count, last paid step, sum of weights and signed contribution separately. Require that the deposits sum to the stored Q within an absolute error of 2 × 10⁻¹². Each action's mass must sum to 1 − (1 − α)^n and the raw counts must match the training census. An untried action retains zero. A missing row remains absent.

Rank legal actions by the original full precision table, breaking ties by lower thrust. Compare the top two. Separate the value gap into the contribution from updates at fuel 8 and the contribution from all other levels. The two terms can have opposite signs. A tie can be selected without a positive gap. Keep counts of unique preferences, those with no update of the selected action, and those with no visit at all to the original reserve. Retain all cases in the table.

The grouping describes where **updates** came from. An exact-reserve update can itself have a bootstrap target learned from other reserves. Terms are computed on the recorded history, with all earlier learned values intact. Subtracting a term does not simulate a different map, enrollment or training policy. The reconstruction makes no claim about what would happen after retraining and provides no teacher input.

## Verification

```sh
python tools/support_credit.py prepare
python tools/support_credit.py run --resume --minutes 25
python tools/support_credit.py check
```

Every small batch has a write-once receipt tied to the original training lock. The report reads the observed deposits and reconstructs the sums. It never trains a policy to build the page. The recorded contributions are exported separately from the original training census.
