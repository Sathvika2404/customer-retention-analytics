# 07 · Findings (historical analysis, validated)

All figures come from `outputs/results.json` and `outputs/tables/`, are re-computed in `tests/` and reconciled in
Power BI (30 / 30). Period: 1 Dec 2009 – 9 Dec 2011; 5,852 known customers; £19.64M gross revenue.

## 1. The business runs on repeat customers, but most new customers don't come back
- 72.4% of customers ordered more than once over the two years; 27.6% ordered once.
- Yet only **21.0%** of a new monthly cohort orders again in the month after acquisition, 21.1% in month 3,
  18.4% in month 6 and **18.4% in month 12** (customer-weighted across cohorts).
- The curve drops once and then flattens: a customer who comes back once tends to keep coming back.

## 2. Customers reorder fast, so 90 days of silence is a meaningful signal
- Median gap between orders: **32 days**; 75th percentile 70 days; 90th percentile 148 days.
- **81%** of repeat orders arrive within 90 days of the previous order (93% within 180).

## 3. The second order is the moment that matters
- For customers acquired Jan–Nov 2010 (full first year observable), those who placed a second order within
  90 days spent **£2,539** on average in their first year, against **£817** for those who didn't (3.1×; medians
  £1,440 vs £426). 1,350 customers vs 1,938.
- Caveat: this is an association, and partly mechanical (the second order is itself revenue). It identifies where
  to focus, not a guaranteed uplift.

## 4. Value is highly concentrated
- The top 1% of customers produce 31% of net revenue; the top 10% produce **63%**; the bottom 50% produce 7%.
- Of 4,261 customers active in the last 365 days, **Champions** (26%) produce **68%** of net revenue.
- **At risk:** 645 customers (15%) who ordered often (3.3 orders on average) but not for a median 121 days;
  £0.80M of net revenue in the last year (10%).
- **Hibernating:** 1,059 customers (25%), 4.6% of revenue.

## 5. Churn prediction: a simple score is as good as the model
Test: customers active on 1 Sep 2011 (4,319; 50.5% churned in the next 90 days). Training: 7 earlier snapshots
(29,893 customer-snapshots; 64.3% churn).

| Model | ROC AUC | PR AUC | Lift @ top 20% |
|---|---|---|---|
| B1 Recency rule (days since last order) | 0.707 | 0.678 | 1.42× |
| B2 RFM score | 0.766 | 0.724 | 1.52× |
| M1 Logistic regression | **0.769** | 0.736 | 1.52× |
| M2 Gradient boosting | ≈0.75 | ≈0.71 | ≈1.45× |

- Logistic regression beats the recency rule by **+0.050 to +0.072** AUC (95% bootstrap CI) but is **statistically
  tied with the RFM score** (−0.002 to +0.007). Gradient boosting scored best during tuning (about 0.83 on the
  validation snapshot) and worst of the models on the test snapshot: it fit patterns that didn't carry forward.
- As a yes/no rule, "no order for more than 75 days" (threshold chosen on training data) catches 76% of churners on
  the test snapshot, with 63% precision.
- The strongest signal is purchase frequency: churn falls from 72.8% for one-order customers to 5.0% for those with
  10+ orders in the prior year (χ² = 863.5, df = 4, p < 0.001; 95% intervals in `outputs/model/`).
- **Calibration:** predicted churn runs above observed in every decile, because the test window (Sep–Nov) is the
  Christmas peak, when fewer customers go quiet (50.5% vs 64.3% in training). The ranking holds; the absolute
  probabilities don't.

## 6. Current risk (scored 9 Dec 2011)
- 4,261 active customers scored; 2,510 (58.9%) above 60% probability. December-to-March is the post-Christmas low
  season, so a high share is expected.
- Estimated revenue at risk over the next 90 days: **£502K** (an estimate, see `docs/06`), the largest share in
  Champions (£161K) and At risk (£115K).

## 7. Revenue context
- 2011 revenue to 9 Dec: £9.47M, **+5.2%** on the same dates in 2010. November is the peak month in both years
  (£1.45M in 2011, £1.43M in 2010).
- Guest checkouts: 23% of lines and 13.1% of revenue cannot be linked to a customer.
