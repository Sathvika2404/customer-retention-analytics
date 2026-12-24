// dim_product: source data/processed/dim_product.parquet (column types are preserved from Parquet)
let
    Source = Parquet.Document(File.Contents(DataFolder & "dim_product.parquet"))
in
    Source
