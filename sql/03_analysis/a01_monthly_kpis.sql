-- a01: monthly revenue, orders and customers. December 2011 is partial (data ends 2011-12-09).
WITH m AS (
    SELECT CAST(date_trunc('month', invoice_date) AS DATE) AS month,
           SUM(revenue) AS revenue,
           SUM(revenue) FILTER (WHERE customer_id IS NULL) AS guest_revenue,
           COUNT(DISTINCT invoice) AS orders,
           COUNT(DISTINCT customer_id) AS active_customers
    FROM fact_sales GROUP BY 1
),
n AS (
    SELECT cohort_month AS month, COUNT(*) AS new_customers FROM dim_customer GROUP BY 1
)
SELECT m.month, m.revenue, m.orders, m.active_customers,
       COALESCE(n.new_customers, 0)                         AS new_customers,
       m.active_customers - COALESCE(n.new_customers, 0)    AS returning_customers,
       ROUND(m.revenue / m.orders, 2)                       AS avg_order_value,
       ROUND(m.guest_revenue / m.revenue, 6)                AS guest_revenue_share,
       m.month = DATE '2011-12-01'                          AS is_partial_month,
       m.month = DATE '2009-12-01'                          AS is_first_month
FROM m LEFT JOIN n USING (month)
ORDER BY m.month
