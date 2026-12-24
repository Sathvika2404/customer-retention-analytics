-- a07: how concentrated customer revenue is (lifetime net revenue, known customers).
WITH r AS (
    SELECT customer_id, lifetime_revenue,
           ROW_NUMBER() OVER (ORDER BY lifetime_revenue DESC, customer_id) AS rk,
           COUNT(*) OVER () AS n, SUM(lifetime_revenue) OVER () AS total
    FROM dim_customer
)
SELECT 'Top 1%'  AS customer_group, ROUND(SUM(lifetime_revenue) FILTER (WHERE rk <= n * 0.01) / MAX(total), 6) AS revenue_share FROM r
UNION ALL SELECT 'Top 10%', ROUND(SUM(lifetime_revenue) FILTER (WHERE rk <= n * 0.10) / MAX(total), 6) FROM r
UNION ALL SELECT 'Top 20%', ROUND(SUM(lifetime_revenue) FILTER (WHERE rk <= n * 0.20) / MAX(total), 6) FROM r
UNION ALL SELECT 'Bottom 50%', ROUND(SUM(lifetime_revenue) FILTER (WHERE rk > n * 0.50) / MAX(total), 6) FROM r
UNION ALL SELECT 'One-order customers (share of customers)',
                 ROUND((SELECT AVG((lifetime_orders = 1)::INT) FROM dim_customer), 6)
