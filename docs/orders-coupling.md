# Does matching the random draws across both policies affect the answer?

This is a **post hoc sensitivity check** on the [conditional spread calculation](orders-spread.md). The six registered deployment priorities, frozen population, exact fresh-choice probabilities and primary intervals remain unchanged. We had observed the endpoint estimates, the 118 non-equivalent launches and the 315 changes requiring two switches. We had not calculated matched random-stream signs or pairwise joint landing probabilities when defining this check. It introduces no new random draws, trained data, action ranks or score thresholds.

## Match by physical tick

Retain the fresh independent uniform rule **within each flight**. The first version assigns independent streams to the two compared arms. In the second version, match the stream on student, launch and decision tick. At every tick choose one of the six orders uniformly and independently of preceding ticks, and apply it to both arms on their respective eligible sets. This is equivalent to a uniform choice within each current set. Draw at every tick even when one flight has a unique action or has ended. Never synchronize by the ordinal number of a tie. Launches and students retain independent streams, including the two starts in SC.

For a given student and launch, write p and q for the two exact marginal landing probabilities. Write c for the probability both arms land. Multiplication yields c = pq for independent streams. For the matched stream, propagate a joint distribution on two physical states and a common time, retaining terminal outcomes once a flight has ended. If either marginal is zero or one then c = pq regardless of dependence. Otherwise compare a forward flow with a separate recursion using the six-order choice frequencies, and check both recovered marginals individually. The shared stream may produce different actions after the physical states diverge.

## What can move?

The probabilities for A minus B taking values −1, 0 and +1 are q−c, 1−p−q+2c and p−c. Hence the mean p−q cannot depend on c. Its variance p+q−2c−(p−q)² can change. For any coupling of the two landing indicators, max(0,p+q−1) ≤ c ≤ min(p,q). Summing the corresponding variance bounds with squared original weights gives a check for independent paired positions. Those bounds refer to arbitrary Bernoulli couplings and need not be attainable by a common stepwise rule.

For each contrast compute the exact sign probabilities once with independent and once with matched streams. Use all original weights and include every zero. Independent signs must agree with the original separate-arm Bernoulli calculation as exact fractions. With matched streams use integer factors containing at most three terms. Check nonnegative mass, normalization, both moments, symmetry under exchanging arms, exact examples on small paired trees and identity with the sealed fresh-choice means. Keep the two SC starts independent, so the probability of four successful landings factors into the two within-start joint probabilities. Apply the two arms' first-choice uniqueness indicators separately for the stricter SC metric.

No change in the realized sign probabilities would count as a valid answer. These distributions describe one evaluation of the fixed historical roster with particular execution noise. They neither modify the six fixed rules nor supply fresh observations for the paired bootstrap. Preserve the same CPU, stop and storage limits. Time the first designated dyad of each panel, preflight polynomial sizes, and use only the recorded inputs and compact validation logs. If exact integration is too large for a contrast, keep the mean, variance and size bound and disclose the missing sign calculation.

## Findings on the conditional distribution

Both independent algorithms agreed. During the matched-stream check, 340 SH positions had genuinely random landings in both arms of the primary comparison. All 340 had positive covariance. Matching leaves the mean at +0.143805531 pp but reduces its execution SD from 0.010608424 to 0.006352626 pp. Exact integration gives zero mass to ties and negative differences. This is a result for the complete historical panel. In SH01 alone, for example, the fresh mean is negative. No SC position had uncertain outcomes in both arms, so sharing the draw did not affect its conditional distribution.

| SH contrast | Both arm outcomes uncertain | SD with shared draws, pp | SD with separate draws, pp | Shared P(negative) | Separate P(negative) |
|---|---:|---:|---:|---:|---:|
| 1127 − peer | 340 | 0.006353 | 0.010608 | 0 | 1.417 × 10⁻⁴³ |
| 1127 − fixed | 321 | 0.006332 | 0.010325 | 0 | 1.023 × 10⁻²⁶⁹ |
| 1127 − 1023 | 326 | 0.006685 | 0.010634 | 6.521 × 10⁻⁹⁴ | 4.864 × 10⁻³² |
| 1104 − 089 | 120 | 0.008552 | 0.010532 | 0.000601149 | 0.004391847 |

## Additional support check after seeing zero negative mass

The first result prompted a direct check for an endpoint counterexample without using any numerical probability threshold. Use SH only, all four existing contrasts and the original matched weights. Enumerate the joint reachable outcome pairs under a shared per-tick stream, with no random numbers and no separate minimization of the two arms. If one arm has a deterministic landing indicator its possible joint outcomes follow directly from the other arm. Otherwise search pairs of physical states and remaining steps. For distinct proposed choices x and y at one tick, a common priority exists exactly when x lies outside the second eligible set or y lies outside the first. If neither is outside then each choice would have to outrank the other. If one is outside, put it first and the other second. For equal choices simply put that action first.

For each position compare the set of possible paired scores with the six existing fixed outcomes and with separate streams. Sum the minimum **paired difference on each position** only for the support of the fresh lottery, where distinct positions have independent streams and each finite priority string has positive probability. Similarly sum the maxima. Check the corresponding endpoint signs against the exact aggregate laws. Do not substitute these bounds for the minimum of the six common whole-panel differences. An additional check tests whether the shared landing events at the same position are nested, which would give c = min(p,q). Keep all zero differences and disclose any violation. This follow-up concerns joint support rather than an additional deployment rule.

Zero as an attainable paired difference needs a separate test. Enumerate attainable integer net landings within each bucket using a bit set. The five bucket widths 107, 89, 71, 53, 35 are pairwise coprime. For a tie the sum of the five ratios must vanish. Multiplying by the product of the widths and reducing modulo each width shows that each bucket net must itself be a multiple of its width. Keep all such multiples, divide by their respective widths, then test whether an integer sum of zero can be formed. This is an exact test even when a gap lies between the lowest and highest scores. Compare the existence of each sign to the exact matched and independent probability calculations on every SH split and on the whole panel.

### Attainable differences at the endpoint

Each range below gives the least and greatest **attainable** difference in percentage points on this complete roster, conditional on the specified random-stream scheme. Distinct student and launch pairs draw independently. The ranges include extremely rare events. They are neither uncertainty intervals nor the range over the six whole-panel priorities.

| SH contrast | Shared per tick | Zero possible? | Separate streams | Zero possible? |
|---|---:|---|---:|---|
| 1127 − peer | +0.023959 to +0.267820 | No | −0.191974 to +0.482180 | Yes |
| 1127 − fixed | +0.196436 to +0.438155 | No | −0.004672 to +0.636897 | No |
| 1127 − 1023 | −0.009629 to +0.257547 | No | −0.214196 to +0.464465 | Yes |
| 1104 − 089 | −0.170635 to +0.272926 | Yes | −0.265873 to +0.368164 | Yes |

All 888 existence checks agreed between the exact probability calculation and [the support search](../tools/orders_support_bounds.py). They cover 36 splits plus the aggregate for four contrasts, two schemes and three signs. There are gaps in the discrete support. For example, both signs are possible for 1127 minus 1023 with shared draws, but an exact tie is impossible.

At every position with both outcomes uncertain the shared draws produced nested landing events. Thus in the four comparisons the probability of two landings at a position reached the upper bound min(p,q). At 301 of the 340 such primary positions the indicators were identical under every shared sequence. That leaves two of the 303 paired positions that tie under all fixed orders but can separate with matched fresh choices. One is SH28, seed 5780589582, B4 index 2, start (1, 1, 3). Both flights can succeed and both can fail. A sequence of fresh common priorities also allows a peer landing while 1127 fails. No single whole-flight priority produces that pair of outcomes here.
