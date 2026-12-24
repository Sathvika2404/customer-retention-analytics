# 02 · Data dictionary

## Source columns (UCI Online Retail II, two Excel sheets stacked)
| Column | Type | Meaning |
|---|---|---|
| Invoice | text | 6-digit invoice number. Starts with `C` = cancellation; `A` = bad-debt adjustment |
| StockCode | text | 5-digit product code, sometimes with a letter suffix; non-product codes include POST, DOT, M, D, BANK CHARGES, AMAZONFEE |
| Description | text | Product name |
| Quantity | integer | Units per line (negative on cancellations) |
| InvoiceDate | timestamp | Invoice date and time |
| Price | decimal | Unit price, GBP |
| Customer ID | number | Anonymous customer number; blank for about 23% of lines (guest checkout) |
| Country | text | Customer's country |
| source_sheet | text | Added at download: `Year 2009-2010` or `Year 2010-2011` |

## Modelled tables (`data/processed/`)
| Table | Grain | Key columns |
|---|---|---|
| `fact_sales` | valid product purchase line | line_id, invoice, invoice_date, customer_id (null = guest), stock_code, country, quantity, unit_price, revenue |
| `fact_cancellations` | product cancellation line | line_id, invoice, invoice_date, customer_id, stock_code, quantity, cancelled_amount (positive GBP) |
| `dim_date` | day, 2009-12-01 to 2011-12-09 | date, year, month_number, year_month, is_partial_month |
| `dim_product` | stock code (upper-cased) | stock_code, product_description (most frequent), median_unit_price |
| `dim_customer` | known customer | customer_id, country, first/last_purchase_date, cohort_month, lifetime_orders, lifetime_gross_revenue, lifetime_cancelled, lifetime_revenue (net), recency_days_at_end, rfm_segment, rfm_r/f/m, orders_365, net_revenue_365, churn_probability, risk_band, revenue_at_risk_estimate |
| `cohort_retention` | cohort month × months since first order | cohort_size, active_customers, retention_rate, is_left_censored, is_partial_month |
| `model_performance` | model | roc_auc, pr_auc, lift_top20, recall_top20, precision_top20, brier, log_loss |
| `churn_by_frequency_band` | order-count band (test snapshot) | customers, churn_rate, ci_low, ci_high (95% Wilson) |
| `calibration_deciles` | risk decile (test snapshot) | customers, mean_predicted, observed_churn |

## Churn model features (`python/churn_model.py`, all measured at the snapshot date S, using orders ≤ S only)
| Feature | Definition |
|---|---|
| recency_days | Days from the last order to S |
| orders_365, orders_90 | Orders in the 365 / 90 days to S |
| revenue_365 | Net revenue (purchases − cancellations) in the 365 days to S |
| revenue_90 | Gross revenue in the 90 days to S |
| tenure_days | Days from the first order ever to S |
| avg_order_value | revenue_365 ÷ orders_365 |
| distinct_products_365 | Sum of distinct products per order, 365 days |
| avg_gap_days | Average days between orders in the 365 days (365 for single-order customers) |
| order_trend | orders_90 − orders in the 90 days before that |
| cancel_rate_365 | Cancelled value ÷ gross purchases, 365 days |
| is_uk | Customer's main country is the United Kingdom |
