-- 02_model.sql: star schema for customer analytics.
-- fact_sales   one row per valid product purchase line (not cancelled, not an adjustment, quantity > 0,
--              price > 0, product code). customer_id is NULL for guest checkouts (kept for revenue totals).
-- fact_cancellations  cancellation lines (negative quantity) of product codes, for return-behaviour features.
-- dim_customer one row per known customer; scores from python/churn_model.py are added at export.

CREATE OR REPLACE TABLE fact_sales AS
SELECT line_id, invoice, invoice_date, invoice_ts, customer_id, stock_code, country,
       quantity, unit_price, line_amount AS revenue
FROM stg_lines
WHERE NOT is_cancellation AND NOT is_adjustment AND NOT is_non_product
  AND quantity > 0 AND unit_price > 0;

CREATE OR REPLACE TABLE fact_cancellations AS
SELECT line_id, invoice, invoice_date, customer_id, stock_code, quantity, -line_amount AS cancelled_amount
FROM stg_lines
WHERE is_cancellation AND NOT is_non_product AND quantity < 0;

CREATE OR REPLACE TABLE dim_date AS
SELECT CAST(d AS DATE) AS date,
       CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
       year(d) AS year, month(d) AS month_number, strftime(d, '%b') AS month_short,
       strftime(d, '%Y-%m') AS year_month, year(d) * 100 + month(d) AS year_month_number,
       CAST(date_trunc('month', d) AS DATE) AS month_start,
       d > DATE '2011-11-30' AS is_partial_month
FROM range(DATE '2009-12-01', DATE '2011-12-10', INTERVAL 1 DAY) t(d);

CREATE OR REPLACE TABLE dim_product AS
SELECT f.stock_code,
       MODE(s.description) AS product_description,
       MEDIAN(f.unit_price) AS median_unit_price
FROM fact_sales f JOIN stg_lines s USING (line_id) GROUP BY f.stock_code;

-- Customer attributes measured at the end of the data (2011-12-09). Country = most frequent on their orders.
CREATE OR REPLACE TABLE dim_customer AS
WITH o AS (
    SELECT customer_id, invoice, MIN(invoice_date) AS order_date, SUM(revenue) AS order_value,
           MODE(country) AS order_country
    FROM fact_sales WHERE customer_id IS NOT NULL GROUP BY customer_id, invoice
)
SELECT customer_id,
       MODE(order_country)                             AS country,
       MODE(order_country) = 'United Kingdom'          AS is_uk,
       MIN(order_date)                                 AS first_purchase_date,
       MAX(order_date)                                 AS last_purchase_date,
       CAST(date_trunc('month', MIN(order_date)) AS DATE) AS cohort_month,
       COUNT(*)                                        AS lifetime_orders,
       SUM(order_value)                                AS lifetime_gross_revenue,
       DATE '2011-12-09' - MAX(order_date)             AS recency_days_at_end
FROM o GROUP BY customer_id;

-- Net customer value = purchases minus cancellations. Two customers placed very large orders that were cancelled
-- almost in full (16446: GBP 168K, 12346: GBP 77K); gross revenue would rank them as the top customers.
ALTER TABLE dim_customer ADD COLUMN lifetime_cancelled DECIMAL(18, 3);
ALTER TABLE dim_customer ADD COLUMN lifetime_revenue DECIMAL(18, 3);
UPDATE dim_customer SET
    lifetime_cancelled = COALESCE((SELECT SUM(x.cancelled_amount) FROM fact_cancellations x
                                   WHERE x.customer_id = dim_customer.customer_id), 0);
UPDATE dim_customer SET lifetime_revenue = GREATEST(lifetime_gross_revenue - lifetime_cancelled, 0);

-- One row per customer order (invoice), used by every customer-level query and by the churn model.
CREATE OR REPLACE TABLE customer_orders AS
SELECT customer_id, invoice, MIN(invoice_date) AS order_date, SUM(revenue) AS order_value,
       COUNT(*) AS lines, COUNT(DISTINCT stock_code) AS distinct_products
FROM fact_sales WHERE customer_id IS NOT NULL
GROUP BY customer_id, invoice;
