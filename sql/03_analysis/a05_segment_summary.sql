-- a05: size and value of each RFM segment.
SELECT segment, COUNT(*) AS customers,
       ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 6)             AS customer_share,
       SUM(monetary)                                          AS revenue_365,
       ROUND(SUM(monetary) / SUM(SUM(monetary)) OVER (), 6)   AS revenue_share,
       ROUND(MEDIAN(recency_days), 1)                         AS median_recency_days,
       ROUND(AVG(frequency), 2)                               AS avg_orders,
       ROUND(AVG(monetary), 2)                                AS avg_revenue
FROM a04_rfm_segments
GROUP BY segment ORDER BY segment
