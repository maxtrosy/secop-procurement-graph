# Statistical indicators

All indicators are descriptive signals for review. They are not evidence of corruption.

- Benford reports the first-digit chi-square goodness-of-fit statistic, p-value and mean absolute deviation (MAD). It is only evaluated for positive contract values and entities with a documented minimum sample size.
- Bunching normalizes contract values by a documented threshold, fits a polynomial to binned counts outside the window immediately below that threshold, and reports observed minus counterfactual mass with a percentile bootstrap interval. The threshold must come from entity/year rules; annual SMMLV alone is not an exact procurement cutoff.
- HHI is `sum((contractor spend / entity-year spend)^2)`, ranging from 0 to 1.
- Single-bidder rate is the share of rows with `unique_bidders = 1` among rows with a valid bidder count. A response count is not always a qualified-bid count.
- Benjamini-Hochberg controls the false discovery rate when many entities are tested.

## Combined score

For each available indicator `x_k` and entity `i`, the score is:

`score_i = sum_k weight_k * (x_ik - mean(x_k)) / sd(x_k)`

Missing indicators contribute zero and equal weights are used by default. The component z-scores are returned with the score so the dashboard can show the calculation. The score is a review prioritization aid, not a black-box model.
