// fact_sales: valid product purchase lines (data/processed/fact_sales.parquet). Grain: one invoice line.
// customer_id is null for guest checkouts; those lines count in revenue but not in customer metrics.
let
    Source  = Parquet.Document(File.Contents(DataFolder & "fact_sales.parquet")),
    WithType = Table.AddColumn(Source, "customer_type",
                 each if [customer_id] = null then "Guest checkout" else "Known customer", type text)
in
    WithType
