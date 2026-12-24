-- 01_staging.sql: typed lines from UCI Online Retail II, with the sheet overlap and exact duplicates removed.
-- {raw} is replaced by the pipeline with data/raw.
--
-- Data-quality rules (docs/03_data_quality.md):
--   * The two source sheets overlap: "Year 2010-2011" repeats 1–9 Dec 2010, already in "Year 2009-2010".
--     Rows from the second sheet dated before 2010-12-10 are dropped.
--   * Exact duplicate rows (every column equal) are kept once.
--   * Stock codes are upper-cased: 170 products appear under both 'NNNNNA' and 'NNNNNa' with the same description
--     (e.g. 85123A / 85123a, WHITE HANGING HEART T-LIGHT HOLDER). Case-insensitive tools such as Power BI would
--     otherwise reject them as duplicate keys, and SQL would split each product's sales in two.
--   * Nothing else is deleted here: cancellations, adjustments, non-product codes and missing customer IDs are
--     flagged, so the analysis layer decides what to exclude and the counts stay auditable.

CREATE OR REPLACE TABLE raw_lines AS
SELECT *, ROW_NUMBER() OVER () AS raw_row
FROM read_csv('{raw}/online_retail_ii.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE stg_lines AS
WITH typed AS (
    SELECT
        raw_row,
        TRIM(Invoice)                                AS invoice,
        TRIM(StockCode)                              AS stock_code_raw,
        UPPER(TRIM(StockCode))                       AS stock_code,
        NULLIF(TRIM(Description), '')                AS description,
        CAST(Quantity AS INTEGER)                    AS quantity,
        CAST(InvoiceDate AS TIMESTAMP)               AS invoice_ts,
        CAST(Price AS DECIMAL(12, 3))                AS unit_price,
        CAST(CAST("Customer ID" AS DOUBLE) AS INTEGER) AS customer_id,
        TRIM(Country)                                AS country,
        source_sheet
    FROM raw_lines
),
no_overlap AS (
    SELECT * FROM typed
    WHERE NOT (source_sheet = 'Year 2010-2011' AND invoice_ts < TIMESTAMP '2010-12-10')
),
dedup AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY invoice, stock_code_raw, description, quantity, invoice_ts, unit_price, customer_id, country
        ORDER BY raw_row) AS dup_rank
    FROM no_overlap
)
SELECT
    raw_row AS line_id, invoice, stock_code, description, quantity, invoice_ts,
    CAST(invoice_ts AS DATE)                                   AS invoice_date,
    unit_price, customer_id, country,
    quantity * unit_price                                      AS line_amount,
    invoice LIKE 'C%'                                          AS is_cancellation,
    invoice LIKE 'A%'                                          AS is_adjustment,
    (stock_code IN ('POST', 'DOT', 'M', 'C2', 'C3', 'D', 'S', 'B', 'BANK CHARGES', 'ADJUST', 'ADJUST2',
                    'AMAZONFEE', 'CRUK', 'GIFT', 'TEST001', 'TEST002')
     OR stock_code LIKE 'GIFT\_%' ESCAPE '\')                  AS is_non_product,
    stock_code_raw <> stock_code                               AS had_lowercase_code
FROM dedup
WHERE dup_rank = 1;
