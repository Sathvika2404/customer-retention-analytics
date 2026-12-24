# KPI reconciliation checklist: Power BI (DAX) vs SQL / Python

Each row runs one DAX query against the native report (`powerbi/RetentionChurn/`) and compares it
with the same figure computed in SQL (`build/retention.duckdb`) or by `python/churn_model.py`.

How to run it:

1. `python python/run_pipeline.py`, then `python python/make_reconciliation_checklist.py`.
2. Open `powerbi/RetentionChurn/RetentionChurn.pbip` in Power BI Desktop and click **Refresh**.
3. `powershell -ExecutionPolicy Bypass -File powerbi\reconciliation\run_checks.ps1`
4. `python python/make_reconciliation_checklist.py` again to fill the Pass column.

Tolerance: £0.01 for amounts, exact for counts, 1e-9 for ratios (1e-6 where the SQL table rounds to 6 dp).

| ID | Check | Measure | Expected (SQL) | Power BI (DAX) | Pass |
|---|---|---|---|---|---|
| C01 | Revenue, all data | Revenue | £19,643,861.64 | £19,643,861.64 | ✅ |
| C02 | Revenue 2010 | Revenue | £9,374,379.51 | £9,374,379.51 | ✅ |
| C03 | Revenue 2011 (to 9 Dec) | Revenue | £9,471,580.96 | £9,471,580.96 | ✅ |
| C04 | Revenue YoY % 2011 (same period) | Revenue YoY % | 5.1610% | 5.1610% | ✅ |
| C05 | Orders 2010 | Orders | 19,627 | 19,627 | ✅ |
| C06 | Active Customers 2011 | Active Customers | 4,214 | 4,214 | ✅ |
| C07 | Average Order Value 2011 | Average Order Value | £519.76 | £519.76 | ✅ |
| C08 | Guest Revenue Share, all data | Guest Revenue Share | 13.1098% | 13.1098% | ✅ |
| C09 | Revenue, United Kingdom | Revenue | £16,801,019.39 | £16,801,019.39 | ✅ |
| C10 | New Customers 2010 | New Customers | 3,364 | 3,364 | ✅ |
| C11 | New Customers Mar 2011 | New Customers | 179 | 179 | ✅ |
| C12 | Returning Customers Nov 2011 | Returning Customers | 1,469 | 1,469 | ✅ |
| C13 | Cancelled Value, all data | Cancelled Value | £716,462.57 | £716,462.57 | ✅ |
| C14 | Customers | Customers | 5,852 | 5,852 | ✅ |
| C15 | Repeat Customer Rate | Repeat Customer Rate | 72.3513% | 72.3513% | ✅ |
| C16 | Net Customer Revenue | Net Customer Revenue | £16,361,548.30 | £16,361,548.30 | ✅ |
| C17 | Segment Customers (active 365 days) | Segment Customers | 4,261 | 4,261 | ✅ |
| C18 | Segment Net Revenue 365, all | Segment Net Revenue 365 | £7,968,120.05 | £7,968,120.05 | ✅ |
| C19 | Segment Revenue Share, Champions | Segment Revenue Share | 68.3942% | 68.3942% | ✅ |
| C20 | Segment Customers, At risk | Segment Customers | 645 | 645 | ✅ |
| C21 | Retention M1 | Retention M1 | 20.9739% | 20.9739% | ✅ |
| C22 | Retention M3 | Retention M3 | 21.0859% | 21.0859% | ✅ |
| C23 | Retention M6 | Retention M6 | 18.4483% | 18.4483% | ✅ |
| C24 | Retention M12 | Retention M12 | 18.4307% | 18.4307% | ✅ |
| C25 | Scored Customers | Scored Customers | 4,261 | 4,261 | ✅ |
| C26 | High Risk Customers | High Risk Customers | 2,510 | 2,510 | ✅ |
| C27 | Revenue at Risk (estimate), all | Revenue at Risk (estimate) | £502,000.99 | £502,000.99 | ✅ |
| C28 | Average Churn Probability | Average Churn Probability | 59.7989% | 59.7989% | ✅ |
| C29 | ROC AUC, logistic regression | ROC AUC | 76.9027% | 76.9027% | ✅ |
| C30 | ROC AUC, RFM baseline | ROC AUC | 76.6491% | 76.6491% | ✅ |

## Sign-off

**30/30 checks passed** on 2026-12-23 19:50, Power BI Desktop 2.161.851.0.
