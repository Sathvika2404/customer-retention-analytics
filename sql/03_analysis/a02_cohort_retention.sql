-- a02: monthly acquisition cohorts. Retention(k) = share of the cohort that ordered in month k after the first.
-- The 2009-12 cohort is left-censored: it contains every customer already trading before the data starts,
-- so it is not a true acquisition cohort and is flagged.
WITH act AS (
    SELECT DISTINCT o.customer_id, c.cohort_month,
           CAST(date_trunc('month', o.order_date) AS DATE) AS active_month
    FROM customer_orders o JOIN dim_customer c USING (customer_id)
),
k AS (
    SELECT cohort_month,
           (year(active_month) - year(cohort_month)) * 12 + month(active_month) - month(cohort_month) AS months_since,
           COUNT(*) AS active_customers
    FROM act GROUP BY ALL
),
size AS (SELECT cohort_month, COUNT(*) AS cohort_size FROM dim_customer GROUP BY 1)
SELECT k.cohort_month, k.months_since, s.cohort_size, k.active_customers,
       ROUND(k.active_customers / s.cohort_size, 6) AS retention_rate,
       k.cohort_month = DATE '2009-12-01'           AS is_left_censored,
       -- the last observable month (2011-12) is partial, so retention there is understated
       (year(k.cohort_month) * 12 + month(k.cohort_month) + k.months_since) = 2011 * 12 + 12 AS is_partial_month
FROM k JOIN size s USING (cohort_month)
ORDER BY 1, 2
