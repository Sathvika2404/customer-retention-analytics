# Customer Retention & Churn Analytics

**Who stays, who leaves, and does a machine-learning model beat a simple rule?** An end-to-end retention analysis
of 1.07 million real e-commerce transactions: SQL data pipeline, cohort and RFM analysis, a leakage-safe churn model
tested against baselines, and a native Power BI report reconciled to SQL.

`SQL (DuckDB)` · `Python (pandas, scikit-learn, SciPy)` · `Power BI (DAX, Power Query)` · `Statistics`

![Executive overview](powerbi/screenshots/01_executive_overview.jpg)

## Executive summary
A UK online gift wholesaler (UCI Online Retail II, Dec 2009 – Dec 2011, 5,852 customers, £19.6M revenue) has no
subscriptions, so churn is defined as **90 days without an order**: 81% of repeat orders arrive within 90 days.

| Finding | Evidence |
|---|---|
| Most new customers don't come back | **21%** of a new cohort orders again the next month; 18% are active in month 12 |
| The second order is the moment that matters | Customers who reorder within 90 days spend **3.1×** more in year one (£2,539 vs £817) |
| Value is concentrated | Top 10% of customers = **63%** of net revenue; Champions (26% of active) = 68% |
| 645 valuable customers are slipping | "At risk" segment: frequent buyers silent for a median 121 days, £0.80M last year |
| The model ties with RFM | Logistic regression AUC **0.769** vs RFM score 0.766; difference CI −0.002 to +0.007 (beats recency 0.707) |

**Recommendation:** run weekly retention lists on the RFM score (as accurate, easier to explain), make the second
order the main acquisition goal, and call the At-risk segment first. These are proposals to test with control
groups, not measured results (`docs/08_recommendations.md`).

## Report pages (native Power BI, tested in Desktop 2.161)
| | |
|---|---|
| ![Cohorts](powerbi/screenshots/02_cohort_retention.jpg) Cohort retention heat map | ![Segments](powerbi/screenshots/03_customer_segments.jpg) RFM segments |
| ![Risk](powerbi/screenshots/04_churn_risk.jpg) Churn risk and call list | ![Model](powerbi/screenshots/05_model_evaluation.jpg) Model vs baselines, calibration |

Plus a drill-through **Customer Detail** page and a hidden QA page. 30 DAX results reconcile to SQL/Python
(`powerbi/KPI_RECONCILIATION_CHECKLIST.md`).

## Data
**Online Retail II**, Daqing Chen, UCI Machine Learning Repository, DOI 10.24432/C5CG6D, **CC BY 4.0**
(`DATA_LICENSE.md`). Real transactions; anonymous customer numbers. Cleaned tables are included in
`data/processed/`; the raw file is downloaded by script.

## Architecture
```mermaid
flowchart LR
  A[UCI zip] --> B[download + SHA-256] --> C[(DuckDB: staging → star schema)]
  C --> D[SQL analysis a01–a08]
  C --> E[Python churn model\n time-based split + baselines]
  C & D & E --> F{25 SQL checks · 9 pytest}
  F --> G[Parquet] --> H[Power BI\n30/30 DAX checks]
```

## Churn model in brief
- **Snapshots:** on the 1st of each month, take customers who ordered in the prior 365 days; features use only
  orders up to that day; label = no order in the next 90 days.
- **Split by time:** 7 training snapshots (Dec 2010 – Jun 2011), tuning on the last; one test snapshot (1 Sep 2011)
  whose label window starts after every training window ends.
- **Baselines:** days since last order; RFM score. **Models:** logistic regression, gradient boosting.
- **Uncertainty:** 1,000-sample bootstrap CIs for AUC differences; calibration by decile; χ² test by frequency band.
- **Honest result:** the model beats recency, ties with RFM; gradient boosting overfit; probabilities run high in
  peak season, so scores are used for ranking.

## Repository guide
| Path | Contents |
|---|---|
| `etl/download_data.py` | Download, stack sheets, SHA-256 manifest |
| `sql/01_staging.sql`, `02_model.sql` | Cleaning and star schema |
| `sql/03_analysis/` | a01 monthly KPIs · a02 cohorts · a03 reorder gaps · a04–a05 RFM · a06 early-repeat value · a07 concentration · a08 countries |
| `sql/04_validation.sql` | 17 blocking + 8 documented checks |
| `python/churn_model.py` | Snapshots, features, baselines, models, bootstrap, calibration, scoring |
| `python/run_pipeline.py` | Runs everything; exports Parquet and `outputs/` |
| `tests/` | Independent pandas re-computation (9 tests) |
| `powerbi/` | PBIP report, Power Query, `measures.dax`, theme, reconciliation, screenshots, build guide |
| `docs/` | 01 problem · 02 dictionary · 03 data quality · 04 cleaning · 05 model · 06 KPIs · 07 findings · 08 recommendations · 09 limitations · 10 testing |
| `learning/` | Walkthrough, decisions, 20 interview Q&A, mistakes, exercises, checklist, pitch, resume bullets |

## Reproduce
```powershell
python -m venv .venv; .venv\Scripts\activate; pip install -r requirements.txt
python etl/download_data.py        # checksum-verified download
python python/run_pipeline.py      # several minutes (includes model bootstrap)
pytest -q
```
Then open `powerbi/RetentionChurn/RetentionChurn.pbip`, set the `DataFolder` parameter, Refresh
(`powerbi/BUILD_GUIDE.md`).

## Status
| Dimension | Status |
|---|---|
| AI-assisted development | ✅ Complete |
| Technical validation | ✅ 17/17 SQL checks, 9/9 tests, 30/30 DAX checks |
| Native dashboard | ✅ Power BI report built and tested in Desktop |
| Independently demonstrated | ☐ Not yet (`AUTHORSHIP.md`) |
| Interview readiness | ☐ Work through `learning/` |
| Approved for publication | ☐ Awaiting owner review |

Built by **Sathvika Bolishetty** with AI assistance; see `AUTHORSHIP.md`. Code MIT; data CC BY 4.0.
