-- a06: first-12-month gross purchase value per customer, for cohorts that have 12 full months of data and are true
-- acquisition cohorts (first purchase 2010-01-01 to 2010-11-30), split by whether they made a second order
-- within 90 days of the first.
WITH c AS (
    SELECT customer_id, first_purchase_date FROM dim_customer
    WHERE first_purchase_date BETWEEN DATE '2010-01-01' AND DATE '2010-11-30'
),
v AS (
    SELECT c.customer_id,
           SUM(o.order_value) FILTER (WHERE o.order_date < c.first_purchase_date + INTERVAL 365 DAY) AS revenue_12m,
           COUNT(*) FILTER (WHERE o.order_date < c.first_purchase_date + INTERVAL 365 DAY)        AS orders_12m,
           COUNT(*) FILTER (WHERE o.order_date > c.first_purchase_date
                              AND o.order_date <= c.first_purchase_date + INTERVAL 90 DAY) > 0    AS repeat_within_90
    FROM c JOIN customer_orders o USING (customer_id) GROUP BY c.customer_id
)
SELECT CASE WHEN repeat_within_90 THEN 'Second order within 90 days' ELSE 'No second order within 90 days' END AS early_behaviour,
       COUNT(*) AS customers,
       ROUND(AVG(revenue_12m), 2)    AS avg_revenue_12m,
       ROUND(MEDIAN(revenue_12m), 2) AS median_revenue_12m,
       ROUND(AVG(orders_12m), 2)     AS avg_orders_12m
FROM v GROUP BY 1 ORDER BY 1 DESC
