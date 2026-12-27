# What can vary on a single run of the frozen test?

This is an **exploratory calculation conditional on the existing students, starts and physics**. The two expectations, the 118 differing SH examples and the deterministic outcomes were already known. The probability of a positive, zero or negative realized difference was not used for selection or any decision threshold. The original [registration](orders-protocol.md) and [probability identity](orders-randomness.md) apply unchanged. No new flights, students, orders, pseudo-random seeds, fitted values, simulated repetitions or statistical tests are required.

## Dependence matters

Under the whole-comparison lottery a single one of the six priorities is chosen uniformly for everybody. Count the six signs directly. All launches using a given rule are coupled. Under the registered stepwise lottery each choice among eligible actions is uniform and refreshed on the next step. Its expected score depends only on the landing probabilities for the individual flights.

To ask a question about the **distribution** of the realized difference under the second lottery, we also need its joint law. For this diagnostic assume fresh independent randomness across arms, students and launches, including the two SC flights. Students and launches are still matched before subtracting scores. The assumption concerns only the random choices during deployment. Reusing the same random stream across matched arms could alter the sign probabilities even if every individual landing probability stayed unchanged. These probabilities measure execution noise on a fixed panel. The original 36-partition resampling answers a different question about uncertainty across splits.

## Exact signs

For each of the four SH contrasts and each single split, as well as the fixed cohort of 36 splits, first separate the launches with landing probability zero or one. On the remaining launches a landing is a Bernoulli outcome with an already verified rational probability `u/d`. Within each bucket, multiply a factor `(d−u) + u z` for each random A outcome. For B multiply `u + (d−u) z` and subtract one from the deterministic offset per random outcome. This counts failures on B as increases to the A-minus-B difference. Normalize once by the product of the positive denominators. Multiply the resulting counts by `lcm(107,89,71,53,35) / bucket size` before combining different buckets. These are the original equal-bucket weights up to the same positive scale. Retain exact integer signs, including zero.

For SC use the same 96 students in each arm and separately consider the two single landings, both landings on the same student and both with two unique first choices. The distribution of a student's double success uses a product of the two probabilities under the independence assumption. The uniqueness filter is deterministic on the two launch masks. No pressure student enters an SH sum.

Check total probability, first and second moments, reversal under exchanging arms, and the reconstructed individual and split scores against both sealed series. Check the algebra and the sign integration independently by enumeration on small rational examples with the same heterogeneous bucket widths. The probability table is calculated with integer coefficients. Display rounding never creates a tie or removes a loss. Report very small nonzero probabilities in scientific notation. Keep the number of positive splits descriptive and distinct from the registered gate.

## Limits

Run from the verified report with the original stop file, project lock, resource guards and CPU limits. Size the arithmetic first. Skip only an optional integration if its count or memory bound is unsafe, record the bound and retain all checked means. Do not use Monte Carlo as a substitute. Verification produces no new raw files. Commands and interpretation accompany results in the [Chinese guide](orders-guide.zh-CN.md).

## Observations on the fixed panel

The largest preflight bound on polynomial and integration storage was 2,194,969 bytes. Exact integration completed for all eight contrasts and their individual partitions. Rates below are probabilities, not percentages. SD is the execution standard deviation of the entire panel difference in percentage points. The whole-order column is the probability of a negative difference under a single uniformly drawn common priority.

| A − B | Fresh mean, pp | Fresh SD, pp | Whole-order P(negative) | Independent fresh P(tie) | Independent fresh P(negative) |
|---|---:|---:|---:|---:|---:|
| SH 1127 − peer | +0.143806 | 0.010608 | 0 | 8.304 × 10⁻⁴⁵ | 1.417 × 10⁻⁴³ |
| SH 1127 − fixed | +0.307699 | 0.010325 | 0 | 0 | 1.023 × 10⁻²⁶⁹ |
| SH 1127 − 1023 | +0.123144 | 0.010634 | 0 | 1.959 × 10⁻³³ | 4.864 × 10⁻³² |
| SH 1104 − 089 | +0.027599 | 0.010532 | 1/3 | 0.00003204 | 0.00439185 |
| SC 1104 − 089, height 14 | 0 | 0 | 0 | 1 | 0 |
| SC 1104 − 089, height 15 | −43.402778 | 4.760871 | 2/3 | 1.412 × 10⁻¹⁸ | 1 − 1.643 × 10⁻¹⁸ |
| SC 1104 − 089, both | −43.402778 | 4.760871 | 2/3 | 1.412 × 10⁻¹⁸ | 1 − 1.643 × 10⁻¹⁸ |
| SC 1104 − 089, both with unique first choices | −76.041667 | 0 | 1 | 0 | 1 |

These numbers concern randomness in executing the stored policies. In particular, the small conditional chance of a negative SH map difference does not establish a reliable advantage of 1104 on fresh partitions. Its six fixed-rule simultaneous intervals still cross zero in the two reversed columns. The [matched-stream sensitivity check](orders-coupling.md) changes only the dependence across paired policies.
