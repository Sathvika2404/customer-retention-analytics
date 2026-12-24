# Power BI build guide

## Option A: open the generated report
1. Run `python python/run_pipeline.py` so `data/processed/*.parquet` exists (already committed).
2. Open `powerbi/RetentionChurn/RetentionChurn.pbip` in Power BI Desktop (tested on 2.161).
3. **Transform data → Edit parameters**: set `DataFolder` to your `...\data\processed\` (keep the trailing backslash).
4. Click **Refresh** (twice if Desktop first asks to refresh relationships).
5. Run the reconciliation (`KPI_RECONCILIATION_CHECKLIST.md`).

To change the report, edit `power_query/*.m`, `measures.dax` or `build_pbip.py`, then run
`python powerbi/build_pbip.py`. Don't save over the generated files from Desktop if you want to keep regenerating.

## Option B: rebuild it by hand (recommended for learning)
1. **Get data → Parquet** for every file in `data/processed/`. In `fact_sales`, add a custom column
   `customer_type = if [customer_id] = null then "Guest checkout" else "Known customer"`.
2. **Model view:** fact_sales → dim_date (invoice_date → date), dim_customer (customer_id), dim_product
   (stock_code); fact_cancellations → dim_date, dim_customer. Many-to-one, single direction. Mark `dim_date` as the
   date table. Leave cohort_retention, model_performance, churn_by_frequency_band and calibration_deciles unrelated.
3. Sort `year_month` by `year_month_number`, `risk_band` by `risk_band_order`, `orders_365_band` by `band_order`.
4. **Enter data** to create an empty `_Measures` table, then add the measures in `measures.dax` folder by folder.
   Watch for the two traps the reconciliation caught: `KEEPFILTERS` in `Segment Customers`, and the explicit
   prior-year window in `Revenue PY`.
5. **Pages** (see `screenshots/`):
   - Executive Overview: year slicer; 6 cards; line chart Revenue by year_month; stacked column of Returning and
     New Customers by year_month; findings text box.
   - Cohort Retention: page filters `is_left_censored = FALSE`, `is_partial_month = FALSE`; 4 retention cards;
     matrix rows cohort_month, columns months_since (filter 1–24), values Retention Rate with background colour
     gradient; line chart of Average Retention by months_since.
   - Customer Segments: page filter excludes "7 Inactive > 365 days"; clustered bar of Segment Customer Share and
     Segment Revenue Share by rfm_segment; segment table.
   - Churn Risk: page filter on the three scored risk bands; cards; column by risk band; observed churn by
     orders_365_band; bar of revenue at risk by segment; call-list table sorted by revenue_at_risk_estimate.
   - Model Evaluation: clustered bar of ROC/PR AUC by model; table with totals off; calibration line by decile.
   - Customer Detail: drill-through on dim_customer[customer_id].
6. Run the reconciliation and compare your numbers.
