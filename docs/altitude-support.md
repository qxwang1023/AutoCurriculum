# How much fuel can a climbing student keep?

[中文](altitude-support.zh-CN.md) · [Main question and decision](altitude-protocol.md) · [Exploratory scope](../configs/altitude-exploration.json) · [Executable proof](../tools/altitude_support.py)

This exploratory bound was derived before the high-altitude index from the dynamics and the full ordinary launch set. No student history or score is needed. It leaves the 394 launches, bucket weights and decision unchanged.

## 116 launches are physically out of reach during practice

Give a student access to all 1,782 feasible ordinary launches and every legal action sequence. Each cell is the largest fuel reserve they can have at this height and speed **before another paid action** during a 24-step practice flight. A concrete path attains each entry.

|Height \ speed|−4|−3|−2|−1|0|+1|
|---:|---:|---:|---:|---:|---:|---:|
|21|18|19|20|20|21|21|
|22|17|18|19|20|20|20|
|23|17|18|19|20|20|20|
|24|17|18|19|19|20|20|

For example, launch at (15, +1, 24) and use `222100000000`. After 12 steps the state is (24, −4, 17) and another practice action is possible. At that height and velocity, reserves from 18 through 24 are impossible on any ordinary practice flight. Map 089 assigns all of them the same row as reserve 17.

|Bucket|B1|B2|B3|B4|B5|Total|
|---|---:|---:|---:|---:|---:|---:|
|Feasible high starts|58|120|96|72|48|394|
|Above the ceiling|58|55|3|0|0|116|
|Reachable at exact fuel|0|65|93|72|48|278|

The raw share is 116 / 394 or 29.441624%. With equal bucket weights it is (58/58 + 55/120 + 3/96) / 5 = 143/480 or 29.791667%. With the entire ordinary inventory, some legal practice path can reach **each of the 394 launch rows**. This says nothing about how often that happens. A split offers fewer practice tasks and a student follows only a small subset of the possible trajectories.

## Deriving the ceiling

Start at $h_0\le16$, $v_0\in\{-4,\ldots,1\}$ with at most 24 fuel. The student has taken $t$ steps and can still take a paid action, so $1\le t\le23$. To arrive at height $h$ with velocity $v$, total expenditure $b$ and altitude satisfy

$$
b = t+v-v_0,\qquad
h = h_0 + t v_0 - \frac{t(t+1)}2 + \sum_{i=1}^{t}(t+1-i)a_i .
$$

Each thrust $a_i$ costs 0, 1 or 2. At equal expenditure the highest endpoint comes from pushing as early as possible. Write $b=2q+r$ for $r$ equal to zero or one. The last term is at most $q(2t-q+1)+r(t-q)$. Enumerate $t,v_0$, keeping choices with $0\le b\le\min(24,2t)$ whose maximum altitude reaches at least $h$. The largest $24-b$ among them bounds the remaining fuel. This relaxation ignores intermediate height limits. A replay from a feasible ordinary start reaches each bound without touching down, escaping above 40 or exhausting the clock. Thus the bound is sharp in all 24 cells.

## Two independent occupancy checks

Forward search expands the earliest visit to each physical state, since arriving earlier at the same state leaves at least as much time. The independent recurrence enumerates predecessors $(h-v,v+1-a,f+a)$ for each target $(h,v,f)$ and propagates source membership through at most 23 nonterminal transitions. Both find 8,926 possible pre-action states and 2,630 distinct rows under map 089. Adding infeasible ordinary launches expands neither set.

For each assigned practice list, every observed pre-action state and key must belong to its reachable set. Consider a flight with an entirely empty table using one fixed priority. If it misses every allocated row through and including its first irreversible loss, changing values on the allocated rows cannot rescue this priority. If it misses even the potentially reachable rows up to that loss, the failure also persists under any legal practice history on that list. One such priority rules out all-six success. Encountering a reachable or allocated row provides no guarantee of success.

Rebuild the bound, 24 paths and both source sets locally with the standard library. Add `--published` to verify the separate 36 NH and 36 SH assignments in a published report.

```powershell
python -S -B tools/altitude_support.py
```
