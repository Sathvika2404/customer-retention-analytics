# 01 · Business problem, objectives and stakeholders

## Context
A UK online gift-ware business (Online Retail II) sells mostly to small retailers and wholesalers who reorder
through the year. There are no subscriptions: a customer is never "cancelled"; they simply stop ordering. The
business knows its revenue but not how well it keeps customers, which ones are slipping away, or whether a
predictive model would help a small retention team.

## Business questions
1. How many customers do we acquire each month, and how many come back? (acquisition, cohort retention)
2. How quickly do customers reorder, and when should silence count as churn? (inter-purchase time)
3. Who are our most valuable customers, and how concentrated is revenue? (RFM segmentation, concentration)
4. What early behaviour predicts long-term value? (second order within 90 days)
5. Which active customers are most likely to stop ordering in the next 90 days, and what is at stake? (churn model)
6. Does a machine-learning model beat the simple rules a manager would use? (baselines)

## Stakeholders and what they need
| Stakeholder | Need | Delivered as |
|---|---|---|
| Head of Sales / Customer success | A weekly list of valuable customers at risk | Churn Risk page: retention call list |
| Marketing | Segments to target and the value of each | Customer Segments page (RFM) |
| Finance / leadership | Retention trend, value concentration, revenue at risk | Executive Overview, Cohort Retention |
| Analytics team | Evidence the model is valid and better than simple rules | Model Evaluation page, `docs/10` |

## Definitions agreed up front
- **Churn (inferred):** an active customer (≥1 order in the previous 365 days) places **no order in the next
  90 days**. This is inactivity, not contractual churn; a "churned" customer can come back.
- **Revenue:** gross purchase value of valid product lines (quantity × unit price, GBP).
  **Net revenue** subtracts cancellations and is used for customer value.

## Success criteria
- Every KPI reconciles between SQL, Python and Power BI.
- The churn model is validated on a later time period than it was trained on, and compared with baselines.
- Recommendations are actionable and labelled as proposals, not measured results.
