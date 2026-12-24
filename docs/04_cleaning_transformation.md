# 04 · Cleaning and transformation

```
UCI zip ─► etl/download_data.py ─► data/raw/online_retail_ii.csv (1,067,371 rows, SHA-256 in MANIFEST.json)
        ─► sql/01_staging.sql  ─► stg_lines (1,033,036)       remove sheet overlap + exact duplicates; type; flag
        ─► sql/02_model.sql    ─► fact_sales (1,003,357)      valid product purchases
                                  fact_cancellations           product cancellations (positive amounts)
                                  dim_customer / dim_product / dim_date / customer_orders (36,594 orders)
        ─► sql/03_analysis     ─► a01…a08                     one table per business question
        ─► python/churn_model  ─► churn_scores, model tables  leakage-safe model + baselines
        ─► sql/04_validation   ─► 25 checks
        ─► data/processed/*.parquet ─► Power BI (30 / 30 DAX checks)
```

## Staging rules (`01_staging.sql`)
1. Read every column as text, then cast explicitly (a failed cast stops the run rather than silently nulling).
2. Drop "Year 2010-2011" rows dated before 2010-12-10 (the overlap).
3. Keep one copy of rows identical in every original column (raw stock code, before upper-casing).
4. Upper-case and trim stock codes.
5. Flag, don't delete: `is_cancellation`, `is_adjustment`, `is_non_product`, `had_lowercase_code`.

## Modelling rules (`02_model.sql`)
- `fact_sales` = not a cancellation, not an adjustment, a product code, quantity > 0 and price > 0.
- `customer_orders` = one row per known customer and invoice, the grain for every customer metric and the model.
- `dim_customer.lifetime_revenue` = gross purchases − cancellations (floored at 0).
- `dim_customer.cohort_month` = month of first purchase.

## Why these choices
- **Flags instead of deletes** keep every exclusion countable (the warnings in `docs/03`).
- **Customer metrics on known customers only**: guest lines can't be tied to a person.
- **Net revenue for value, gross revenue for sales KPIs**: order counts and AOV describe what was ordered; customer
  value must not count orders that were cancelled.
