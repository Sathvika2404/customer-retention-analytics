-- a03: days between consecutive orders of the same customer. Used to choose the churn window:
-- if most repeat orders arrive within N days, a customer silent for N days is unlikely to return soon.
WITH g AS (
    SELECT customer_id, order_date,
           order_date - LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date, invoice) AS gap_days
    FROM customer_orders
)
SELECT COUNT(gap_days)                                         AS repeat_orders,
       QUANTILE_CONT(gap_days, 0.50)                           AS p50_days,
       QUANTILE_CONT(gap_days, 0.75)                           AS p75_days,
       QUANTILE_CONT(gap_days, 0.90)                           AS p90_days,
       ROUND(AVG((gap_days <= 30)::INT), 6)                    AS share_within_30,
       ROUND(AVG((gap_days <= 60)::INT), 6)                    AS share_within_60,
       ROUND(AVG((gap_days <= 90)::INT), 6)                    AS share_within_90,
       ROUND(AVG((gap_days <= 180)::INT), 6)                   AS share_within_180
FROM g WHERE gap_days IS NOT NULL AND gap_days > 0
