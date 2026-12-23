# What can go wrong inside a shared fuel group?

This is an additional **descriptive diagnostic** designed after R scoring started. It changes none of the eight tests or the selected methods. The code runs when a completed study is reported. The student and teacher do not call it.

Take a feasible launch and keep its height, velocity and remaining horizon fixed. For each fuel map, ask whether a first action that rules out a soft landing at that launch still permits a soft landing at a higher fuel level in the **same** row. More available fuel cannot invalidate a feasible action sequence. Checking the highest fuel in the group therefore suffices. Count every launch with at least one such additional action, giving one vote to each of the 1,782 feasible starts. Also count distinct rows used by these starts. A map that isolates every reserve could remove this difference while sacrificing sample sharing.

The [reserve table](../report/practice_bins.csv) uses one row per feasible launch. Each three-bit text mask, from left to right, corresponds to thrust 0, 1 and 2. A 1 in the base mask means that the action admits some soft-landing continuation within 24 steps. Each additional mask describes actions gained at a larger reserve within that grouping. The [viewer](../report/practice.html?lang=en#errors) highlights the row containing the selected fuel.

The [miss table](../report/practice_errors.csv) then checks each **actual** first irreversible action with its own remaining horizon. If that action would be feasible at a higher reserve in the same row, the table shows the lowest such reserve. It also reports how often the student tried that action there or at a larger reserve in that row, and how often the training flight landed. An incomplete final lesson never counts as a landing. Blank reserve fields mean no higher reserve in the row would have opened the action.

These checks distinguish structural ambiguity, recorded practice and a learned preference. They cannot establish that an individual training transition caused the error. A successful training flight may have had a different number of steps remaining. The unit for statistical inference about the learned policy remains a paired partition, with all registered starts included.

## Observations

|Method|Distinct rows at feasible starts|Starts with extra viable moves|Strict errors|Of these, viable higher|Tried higher|Landed higher|
|---|---:|---:|---:|---:|---:|---:|
|Fixed 013|244|82|547|413|402|367|
|Fixed 048|156|92|449|371|371|365|
|Fixed 089|133|101|234|231|231|231|
|Live 106 with 089|133|101|115|112|112|112|
|Peer with 089|133|101|156|151|151|151|

Broader sharing in 089 produced more start states with some ambiguity than 048, yet fewer realized strict errors. Among paired flights, 324 old failures turned into successes and 109 old successes turned into failures. The two maps differ in where they place the boundary as well as how many rows they use. The table does not isolate either change.

For live teaching, 114 of 115 irreversible mistakes occurred at launch. In 107 the student burned fuel while coasting was viable. The most frequent miss was [15, −4, 8](../report/practice.html?lang=en&split=R02&seed=1466909447&task=349&cp=20&left=live&right=yoked), with 54 failures out of 56. The first legal action permitting a soft landing is uniquely zero thrust. This student preferred one unit, scoring 0.858734 against 0.833344 for coasting. It had used thrust one 153 times at higher reserves in the same row. Of these, 68 were on successful training flights. With only eight units at launch it had no exact training visit. The higher-reserve count and the most frequent miss count overlap.
