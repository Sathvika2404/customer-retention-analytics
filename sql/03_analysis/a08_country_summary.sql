-- a08: customers and revenue by country (known customers).
SELECT c.country, COUNT(*) AS customers, SUM(c.lifetime_revenue) AS revenue,
       ROUND(SUM(c.lifetime_revenue) / SUM(SUM(c.lifetime_revenue)) OVER (), 6) AS revenue_share,
       ROUND(AVG((c.lifetime_orders > 1)::INT), 6) AS repeat_customer_rate
FROM dim_customer c GROUP BY 1 ORDER BY revenue DESC
