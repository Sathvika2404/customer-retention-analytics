// cohort_retention: source data/processed/cohort_retention.parquet (column types are preserved from Parquet)
let
    Source = Parquet.Document(File.Contents(DataFolder & "cohort_retention.parquet"))
in
    Source
