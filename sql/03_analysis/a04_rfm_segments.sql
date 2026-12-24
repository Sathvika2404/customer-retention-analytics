-- a04: RFM segmentation at the end of the data (2011-12-09), customers with an order in the last 365 days.
-- Scores 1-5 by quintile (5 = best). Monetary = net of cancellations in the same 365 days.
-- Segment rules are documented in docs/06_kpi_definitions.md.
WITH gross AS (
    SELECT customer_id,
           DATE '2011-12-09' - MAX(order_date)  AS recency_days,
           COUNT(*)                             AS frequency,
           SUM(order_value)                     AS gross_value
    FROM customer_orders
    WHERE order_date > DATE '2011-12-09' - INTERVAL 365 DAY
    GROUP BY customer_id
),
canc AS (
    SELECT customer_id, SUM(cancelled_amount) AS cancelled FROM fact_cancellations
    WHERE invoice_date > DATE '2011-12-09' - INTERVAL 365 DAY AND customer_id IS NOT NULL GROUP BY 1
),
base AS (
    SELECT g.customer_id, g.recency_days, g.frequency,
           GREATEST(g.gross_value - COALESCE(c.cancelled, 0), 0) AS monetary
    FROM gross g LEFT JOIN canc c USING (customer_id)
),
s AS (
    SELECT *,
           6 - NTILE(5) OVER (ORDER BY recency_days, customer_id) AS r,
           NTILE(5) OVER (ORDER BY frequency, monetary, customer_id) AS f,
           NTILE(5) OVER (ORDER BY monetary, customer_id) AS m
    FROM base
)
SELECT customer_id, recency_days, frequency, ROUND(monetary, 2) AS monetary, r, f, m,
       CASE
           WHEN r >= 4 AND f >= 4                 THEN '1 Champions'
           WHEN r >= 3 AND f >= 3                 THEN '2 Loyal'
           WHEN r >= 4 AND f <= 2                 THEN '3 New or promising'
           WHEN r <= 2 AND f >= 3                 THEN '4 At risk'
           WHEN r = 3                             THEN '5 Needs attention'
           ELSE                                        '6 Hibernating'
       END AS segment
FROM s
ORDER BY customer_id
