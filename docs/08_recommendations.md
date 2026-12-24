# 08 · Recommendations

These are **proposals** based on the historical analysis in `docs/07`. None has been tested; the expected effects
are hypotheses to measure, not results.

| # | Recommendation | Evidence | How to measure it |
|---|---|---|---|
| 1 | **Run retention on the RFM score, not a model.** Refresh weekly; it ranks as well as logistic regression and anyone can explain it | §5: AUC 0.766 vs 0.769, difference not significant | Track lift of the weekly list against the 1.5× seen in testing |
| 2 | **Make the second order the main acquisition goal.** A timed follow-up (offer or account call) within 30–60 days of the first order, inside the 32-day median reorder gap | §1, §2, §3 | A/B test: randomise new customers to follow-up vs none; compare 90-day repeat rate |
| 3 | **Call the "At risk" segment first.** 645 customers, high past frequency, £0.80M last year; start with the highest estimated revenue at risk (Churn Risk page list) | §4, §6 | Hold out a random 20% of the list as control; compare reorder rate over 90 days |
| 4 | **Protect Champions with service, not discounts.** 26% of active customers, 68% of revenue: account management and early access to seasonal ranges | §4 | Champion retention month over month; avoid discount-driven margin loss |
| 5 | **Use 75 days of silence as an alert** in the CRM | §5: catches 76% of churners at 63% precision | Alert volume and the share of alerted customers who reorder after contact |
| 6 | **Reduce guest checkout** (incentivise account creation) so 13% of revenue becomes analysable | §7 | Share of revenue with a customer ID |
| 7 | **Recalibrate by season** before using churn probabilities for forecasts or budgets | §5 calibration | Calibration by decile on each new quarter |

## What the data cannot tell us
- Why customers leave (no service, price or competitor data).
- Whether any intervention works: only a controlled test can show that (see the "How to measure" column).
