# 05 · Data model and architecture

## Star schema (Power BI and SQL)
```mermaid
erDiagram
    dim_date ||--o{ fact_sales : "invoice_date"
    dim_customer ||--o{ fact_sales : "customer_id"
    dim_product ||--o{ fact_sales : "stock_code"
    dim_date ||--o{ fact_cancellations : "invoice_date"
    dim_customer ||--o{ fact_cancellations : "customer_id"
    fact_sales { int line_id string invoice date invoice_date int customer_id string stock_code double revenue }
    fact_cancellations { int line_id date invoice_date int customer_id double cancelled_amount }
    dim_customer { int customer_id string rfm_segment double churn_probability double lifetime_revenue }
    dim_product { string stock_code string product_description }
    dim_date { date date int year string year_month }
```
Disconnected tables (no relationships, each feeds one page): `cohort_retention`, `model_performance`,
`churn_by_frequency_band`, `calibration_deciles`.

- All relationships are many-to-one, single direction (dimension filters fact).
- `dim_date` is marked as the date table. 2011 is a partial year, so prior-year measures use an explicit date window
  (see `docs/10`).
- Customer attributes measured at the end of the data (segment, churn score) live on `dim_customer`, so slicing by
  segment filters the facts too.

## Architecture
```mermaid
flowchart LR
  A[UCI zip] --> B[download + SHA-256] --> C[(DuckDB: staging → star schema)]
  C --> D[SQL analysis a01–a08]
  C --> E[Python churn model\n time-based split, baselines]
  C & D & E --> F{25 SQL checks + 9 pytest}
  F --> G[Parquet] --> H[Power BI report\n30/30 DAX checks]
```
