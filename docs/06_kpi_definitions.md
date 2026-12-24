# 06 · KPI definitions and calculation logic

| KPI | Definition | SQL / Python | DAX |
|---|---|---|---|
| Revenue | Σ quantity × unit price, valid product lines (gross, GBP) | a01 | `Revenue` |
| Orders | Distinct invoices | a01 | `Orders` |
| Average order value | Revenue ÷ orders | a01 | `Average Order Value` |
| Active customers | Distinct known customers with an order in the period | a01 | `Active Customers` (DISTINCTCOUNTNOBLANK) |
| New customers | Customers whose first purchase falls in the period | a01 | `New Customers` |
| Returning customers | Active − new | a01 | `Returning Customers` |
| Guest revenue share | Revenue with no customer ID ÷ revenue | profile | `Guest Revenue Share` |
| Revenue YoY % | Revenue ÷ revenue for the same dates a year earlier − 1 | reconciliation C04 | `Revenue YoY %` |
| Repeat customer rate | Customers with > 1 order ÷ customers | a07 | `Repeat Customer Rate` |
| Net customer revenue | Purchases − cancellations, per customer | dim_customer | `Net Customer Revenue` |
| Retention (month k) | Cohort customers active in month k after first purchase ÷ cohort size; weighted across cohorts; excludes the left-censored Dec-2009 cohort and the partial Dec-2011 month | a02 | `Retention M1/M3/M6/M12` |
| Inter-purchase time | Days between consecutive orders of a customer (same-day orders excluded) | a03 | — |
| RFM scores | Quintiles (1–5, 5 best) of recency, frequency (ties broken by monetary), net monetary, last 365 days | a04 | columns on dim_customer |
| Segment revenue share | Segment net revenue (365 days) ÷ all segments | a05 | `Segment Revenue Share` |
| Churn (label) | Active at snapshot S (order in S−365…S) and no order in S…S+90 | churn_model.py | — |
| Churn probability | Logistic-regression score at 9 Dec 2011 | churn_model.py | `Average Churn Probability` |
| Revenue at risk (estimate) | Churn probability × (net revenue last 365 days × 90/365) | churn_model.py | `Revenue at Risk (estimate)` |
| ROC AUC | Probability a random churner is ranked above a random non-churner (0.5 = random) | churn_model.py | `ROC AUC` |
| PR AUC | Area under precision-recall curve (base rate = churn rate) | churn_model.py | `PR AUC` |
| Lift at top 20% | Churn rate in the 20% highest-scored ÷ overall churn rate | churn_model.py | `Lift Top 20%` |

## RFM segment rules
| Segment | Rule |
|---|---|
| 1 Champions | R ≥ 4 and F ≥ 4 |
| 2 Loyal | R ≥ 3 and F ≥ 3 (not Champions) |
| 3 New or promising | R ≥ 4 and F ≤ 2 |
| 4 At risk | R ≤ 2 and F ≥ 3 |
| 5 Needs attention | R = 3 (and F ≤ 2) |
| 6 Hibernating | everything else (R ≤ 2, F ≤ 2) |

## Revenue at risk is an estimate
It is not an observed loss. It assumes a churned customer would otherwise have spent their recent average, and it
uses probabilities that run high in peak season (see `docs/07` §5). Use it to rank and size, not to forecast.
