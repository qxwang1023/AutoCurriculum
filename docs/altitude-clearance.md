# Which action made a soft landing impossible?

[中文](altitude-clearance.zh-CN.md) · [Shortest durations](altitude-duration.md) · [Arithmetic](../autocurriculum/altitude/clearance.py) · [Exhaustive check](../tools/altitude_clearance.py) · [Protocol](altitude-protocol.md)

This exploratory check uses integer arithmetic to identify the last viable step. It is independent of the original fuel recursion, the exact-state search and the shortest-duration graph. Training, task selection and primary scoring never use these equations.

## Two different losses

- At $(24,-4,10)$, thrust 2 leads to $(21,-3,8)$. There is room to brake, but even the cheapest remaining flight costs 9 fuel units. Only 8 remain. The loss occurs on the first action, potentially many steps before the crash.
- At $(6,-3,8)$, thrust 0 leads to $(2,-4,8)$. All the fuel is still there. Braking as quickly as possible now requires a descent of $3+2+1=6$ units. Even unlimited time and fuel cannot rescue the flight.

Let $h,v,f,L$ denote height, signed velocity, fuel and steps remaining, including the current action. Thrust $a$ is 0, 1 or 2 and cannot exceed $f$. For an airborne state with height in 1–40, check geometry first.

- When $v<0$, braking takes at least $v(v+1)/2$ units of height.
- When $v\ge0$, a further rise of $v(v-1)/2$ is unavoidable. The high point must be at most 40.

If these conditions hold, define

$$
Q=h+\frac{v(v-1)}{2},\quad s=\lceil\sqrt{4Q}\rceil=1+\operatorname{isqrt}(4Q-1).
$$

The minimum duration and minimum fuel required to land softly are

$$
d=s+v-1,\qquad f_{\min}=s-2.
$$

A successful continuation exists exactly when $L\ge d$ and $f\ge f_{\min}$. Check contact and ceiling escape before applying the airborne formula. A soft contact counts even on the last available action.

## Lower bound and construction

Suppose a flight lands softly in $t$ steps. Its terminal velocity must be $-1$, so $t\ge|v+1|$ and total fuel consumption equals $t-v-1$. Velocity can decrease by at most one per step. From step $i$ onward it must also be possible to return to $-1$ by the last step. These constraints bound each new velocity $u_i$ from below.

$$
u_i\ge q_i=\max(v-i,\ i-t-1).
$$

Set $k=\lfloor(t+v+1)/2\rfloor$. Sum the two parts, the first $k$ terms and the remaining $t-k$. The maximum possible descent is

$$
M(t,v)=-\sum_{i=1}^t q_i
=\left\lfloor\frac{(t-v+1)^2}{4}\right\rfloor-\frac{v(v-1)}2.
$$

Reaching the surface requires $M(t,v)\ge h$, equivalent to $t\ge s+v-1$. The geometric conditions ensure this bound is at least one and at least $|v+1|$. Take $t=s+v-1$, $w=\lfloor s/2\rfloor$ and $r=M(t,v)-h$. By minimality of $s$,

$$
0\le r < \lfloor s^2/4\rfloor-\lfloor(s-1)^2/4\rfloor=w.
$$

If $r=0$, take $u_i=q_i$ throughout. Otherwise the last $w$ terms, starting at $i=t+1-w$, are $-w,-w+1,\ldots,-1$. Increase the first $r$ terms of that suffix by one each. The velocity just before the adjustment is $-w$ or $-w+1$. Thus adjacent velocities still differ by at most one and the final velocity stays fixed. The total descent drops by exactly $r$. When braking from the initial velocity already uses all available height, $r=0$ and the construction leaves that velocity alone.

Adjusted velocities remain negative. The initial rise is already the smallest possible and stays below or at the ceiling. First contact during descent occurs on the last step. Expenditure is nonnegative at every step, so total fuel also suffices at each intermediate step. The [executable construction](../tools/altitude_clearance.py) runs only in the physics audit with no learner present.

## Slack in height units

Let $X=\min(f+2,L-v+1)$. At a viable state $X\ge2$. The slack in the fuel and time constraints measured in units of height is

$$
R=\lfloor X^2/4\rfloor-Q.
$$

After the geometry check and for $X\ge0$, the condition $R\ge0$ is equivalent to viability. A negative $X$ already rules out success. Squaring it would be misleading. Height slack and spare fuel $f-f_{\min}$ use different scales.

Thrust $a$ reduces $X$ by $a$. Using the successor before clipping negative height to zero, the change in $Q$ is $av+a(a-1)/2$. This gives three possible reductions of $R$.

| Thrust | Height slack consumed |
|---:|---:|
| 0 | 0 |
| 1 | $\lfloor X/2\rfloor+v$ |
| 2 | $X+2v$ |

Each reduction is nonnegative from a viable state. For a descending vehicle, braking feasibility implies $X\ge-2v$. In the first example $X=12$ and $Q=34$, leaving two units of height slack. The three possible thrusts consume 0, 2 and 4 units. Thrust 2 overspends the margin. Thrust 0 leaves $R$ intact but can still lose the flight to hard contact or insufficient braking space. Maximum thrust avoids these two losses from a viable state while leaving other constraints in play.

The difference between the duration allowed by fuel and by the clock, $f+v+1-L$, is invariant. When fuel starts tighter, a time shortfall cannot occur alone. When time starts tighter, a fuel shortfall cannot occur alone. Both limits can still be exceeded in the same action. The report cross-tabulates actual first losses by thrust and constraint, sharing loss evenly over the failed orders at each student–launch position. Counting possible boundary crossings cannot tell us how often a policy encounters them.

```sh
python -S -B tools/altitude_clearance.py
```

The check ranges over heights 1–40, velocities −32 to 31, fuel 0–24 and 1–24 actions left. It checks feasibility at each state, the allowed actions and a shortest-duration witness for each geometrically viable height and velocity. The physical bound cannot establish why a curriculum led a student to take a particular action.
