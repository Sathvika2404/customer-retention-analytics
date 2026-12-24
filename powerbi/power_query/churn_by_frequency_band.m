// churn_by_frequency_band: source data/processed/churn_by_frequency_band.parquet (column types are preserved from Parquet)
let
    Source = Parquet.Document(File.Contents(DataFolder & "churn_by_frequency_band.parquet"))
in
    Source
