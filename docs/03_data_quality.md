# 03 · Data quality assessment

`sql/04_validation.sql` runs 25 checks on every pipeline run: 17 must return 0 (the run fails otherwise) and
8 measure documented characteristics of the data. Latest run: **17 / 17 passed, 8 documented warnings, 0 errors**
(`outputs/tables/validation_results.csv`).

## Issues found and how each was handled
| # | Issue | Size | Handling |
|---|---|---|---|
| 1 | **The two Excel sheets overlap.** "Year 2010-2011" repeats 1–9 Dec 2010, already in "Year 2009-2010" | 22,523 rows | Dropped from the second sheet. A check confirms every dropped row has an identical copy in the first sheet |
| 2 | Exact duplicate rows (every column equal) | 11,812 rows | Kept once |
| 3 | **Product codes in two letter cases** (85123A and 85123a, same product) | 172 codes | Upper-cased. Found when Power BI refused the product key as duplicate; SQL would otherwise split each product's sales in two |
| 4 | No customer ID (guest checkout) | 235,151 lines (23%) | Kept in revenue totals; excluded from every customer metric. 13.1% of revenue |
| 5 | Cancellations (invoice starts with C, negative quantity) | 19,104 lines | Separated into `fact_cancellations`; subtracted for net customer value; used as a model feature |
| 6 | Non-product lines: postage, Amazon fees, bank charges, manual adjustments, vouchers, test items | 5,801 lines | Excluded from sales |
| 7 | Non-cancelled lines with quantity ≤ 0 or price ≤ 0 (stock write-offs, "damaged", free samples) | 6,019 lines | Excluded from sales |
| 8 | Bad-debt adjustment invoices (start with A) | 6 lines | Excluded |
| 9 | **Large orders cancelled in full** (customer 16446: £168K; 12346: £77K) | 2 customers | Net revenue used for customer value, so they don't rank as top customers |
| 10 | December 2011 ends on the 9th | 1 month | Flagged partial; excluded from cohort headline figures; prior-year comparisons use the same dates |
| 11 | First cohort (Dec 2009) contains every customer already trading when the data starts | 1 cohort | Flagged left-censored; excluded from retention figures |

## Integrity checks that pass
- Raw rows = staged rows + overlap + duplicates (no row lost or invented).
- Fact revenue equals the qualifying staged lines to the penny; monthly revenue sums to the fact total.
- Every fact key exists in its dimension; customer and line keys are unique.
- New customers per month sum to the number of customers; month-0 retention is 100% for every cohort.
- RFM covers exactly the customers active in the last 365 days.

## Independent re-computation
`tests/test_pipeline.py` re-reads the raw CSV with pandas (no SQL), re-applies the rules, and checks row counts,
revenue, customers, inter-purchase gaps, month-1 retention and the test-set churn label. 9 / 9 pass.
