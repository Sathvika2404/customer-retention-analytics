-- 04_validation.sql: data-quality and reconciliation checks. One row per check.
-- `failures` must be 0 for severity = error (the pipeline exits non-zero otherwise);
-- severity = warn rows are documented data characteristics (docs/03_data_quality.md).
CREATE OR REPLACE TABLE validation_results AS
SELECT * FROM (
    -- ---------- staging
    SELECT 'raw rows = staged + sheet overlap + exact duplicates' AS check_name, 'error' AS severity,
           ABS((SELECT COUNT(*) FROM raw_lines)
               - (SELECT COUNT(*) FROM stg_lines)
               - (SELECT COUNT(*) FROM raw_lines WHERE source_sheet = 'Year 2010-2011'
                    AND CAST(InvoiceDate AS TIMESTAMP) < TIMESTAMP '2010-12-10')
               - (SELECT COUNT(*) - COUNT(DISTINCT (Invoice, StockCode, Description, Quantity, InvoiceDate, Price, "Customer ID", Country))
                  FROM raw_lines WHERE NOT (source_sheet = 'Year 2010-2011' AND CAST(InvoiceDate AS TIMESTAMP) < TIMESTAMP '2010-12-10'))) AS failures
    UNION ALL SELECT 'sheet overlap rows are exact copies of first-sheet rows', 'error',
           (SELECT COUNT(*) FROM (
               SELECT Invoice, StockCode, Description, Quantity, InvoiceDate, Price, "Customer ID", Country FROM raw_lines
               WHERE source_sheet = 'Year 2010-2011' AND CAST(InvoiceDate AS TIMESTAMP) < TIMESTAMP '2010-12-10'
               EXCEPT ALL
               SELECT Invoice, StockCode, Description, Quantity, InvoiceDate, Price, "Customer ID", Country FROM raw_lines
               WHERE source_sheet = 'Year 2009-2010'))
    UNION ALL SELECT 'no NULL invoice, stock code, date, quantity or price', 'error',
           (SELECT COUNT(*) FROM stg_lines WHERE invoice IS NULL OR stock_code IS NULL OR invoice_ts IS NULL
               OR quantity IS NULL OR unit_price IS NULL)
    UNION ALL SELECT 'dates within 2009-12-01 and 2011-12-09', 'error',
           (SELECT COUNT(*) FROM stg_lines WHERE invoice_date NOT BETWEEN DATE '2009-12-01' AND DATE '2011-12-09')
    -- ---------- model integrity
    UNION ALL SELECT 'fact_sales line_id unique', 'error',
           (SELECT COUNT(*) - COUNT(DISTINCT line_id) FROM fact_sales)
    UNION ALL SELECT 'fact_sales has only positive quantity and price', 'error',
           (SELECT COUNT(*) FROM fact_sales WHERE quantity <= 0 OR unit_price <= 0)
    UNION ALL SELECT 'fact_sales revenue = qualifying staged lines (to the penny)', 'error',
           (SELECT CAST(ABS((SELECT SUM(revenue) FROM fact_sales) - (SELECT SUM(line_amount) FROM stg_lines
               WHERE NOT is_cancellation AND NOT is_adjustment AND NOT is_non_product AND quantity > 0 AND unit_price > 0)) > 0.005 AS INT))
    UNION ALL SELECT 'every fact stock_code in dim_product', 'error',
           (SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_product p USING (stock_code) WHERE p.stock_code IS NULL)
    UNION ALL SELECT 'every known fact customer in dim_customer', 'error',
           (SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_customer c USING (customer_id)
             WHERE f.customer_id IS NOT NULL AND c.customer_id IS NULL)
    UNION ALL SELECT 'dim_customer customer_id unique', 'error',
           (SELECT COUNT(*) - COUNT(DISTINCT customer_id) FROM dim_customer)
    UNION ALL SELECT 'every fact date in dim_date', 'error',
           (SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_date d ON f.invoice_date = d.date WHERE d.date IS NULL)
    UNION ALL SELECT 'customer_orders revenue = known-customer fact revenue', 'error',
           (SELECT CAST(ABS((SELECT SUM(order_value) FROM customer_orders)
               - (SELECT SUM(revenue) FROM fact_sales WHERE customer_id IS NOT NULL)) > 0.005 AS INT))
    -- ---------- analysis reconciliation
    UNION ALL SELECT 'a01 monthly revenue sums to fact revenue', 'error',
           (SELECT CAST(ABS((SELECT SUM(revenue) FROM a01_monthly_kpis) - (SELECT SUM(revenue) FROM fact_sales)) > 0.005 AS INT))
    UNION ALL SELECT 'a01 new customers sum to dim_customer rows', 'error',
           ABS((SELECT SUM(new_customers) FROM a01_monthly_kpis) - (SELECT COUNT(*) FROM dim_customer))
    UNION ALL SELECT 'a02 month-0 retention is 100% for every cohort', 'error',
           (SELECT COUNT(*) FROM a02_cohort_retention WHERE months_since = 0 AND retention_rate <> 1)
    UNION ALL SELECT 'a04 RFM covers every customer active in the last 365 days', 'error',
           ABS((SELECT COUNT(*) FROM a04_rfm_segments)
               - (SELECT COUNT(DISTINCT customer_id) FROM customer_orders WHERE order_date > DATE '2011-12-09' - INTERVAL 365 DAY))
    UNION ALL SELECT 'a05 segment customers sum to a04 rows', 'error',
           ABS((SELECT SUM(customers) FROM a05_segment_summary) - (SELECT COUNT(*) FROM a04_rfm_segments))
    -- ---------- documented data characteristics
    UNION ALL SELECT 'DQ sheet-overlap rows removed (1-9 Dec 2010 in both sheets)', 'warn',
           (SELECT COUNT(*) FROM raw_lines WHERE source_sheet = 'Year 2010-2011'
               AND CAST(InvoiceDate AS TIMESTAMP) < TIMESTAMP '2010-12-10')
    UNION ALL SELECT 'DQ exact duplicate rows removed', 'warn',
           (SELECT COUNT(*) FROM raw_lines) - (SELECT COUNT(*) FROM stg_lines)
           - (SELECT COUNT(*) FROM raw_lines WHERE source_sheet = 'Year 2010-2011'
               AND CAST(InvoiceDate AS TIMESTAMP) < TIMESTAMP '2010-12-10')
    UNION ALL SELECT 'DQ staged lines with no customer ID (guest checkout)', 'warn',
           (SELECT COUNT(*) FROM stg_lines WHERE customer_id IS NULL)
    UNION ALL SELECT 'DQ cancellation lines (invoice starts with C)', 'warn',
           (SELECT COUNT(*) FROM stg_lines WHERE is_cancellation)
    UNION ALL SELECT 'DQ non-product lines (postage, fees, manual adjustments, vouchers, tests)', 'warn',
           (SELECT COUNT(*) FROM stg_lines WHERE is_non_product)
    UNION ALL SELECT 'DQ non-cancelled lines with quantity <= 0 or price <= 0', 'warn',
           (SELECT COUNT(*) FROM stg_lines WHERE NOT is_cancellation AND (quantity <= 0 OR unit_price <= 0))
    UNION ALL SELECT 'DQ product codes that appeared in two letter cases (upper-cased in staging)', 'warn',
           (SELECT COUNT(DISTINCT stock_code) FROM stg_lines WHERE had_lowercase_code AND NOT is_non_product
              AND stock_code IN (SELECT stock_code FROM stg_lines WHERE NOT had_lowercase_code))
    UNION ALL SELECT 'DQ bad-debt adjustment invoices (start with A)', 'warn',
           (SELECT COUNT(*) FROM stg_lines WHERE is_adjustment)
)
