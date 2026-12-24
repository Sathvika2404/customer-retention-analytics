// fact_cancellations: source data/processed/fact_cancellations.parquet (column types are preserved from Parquet)
let
    Source = Parquet.Document(File.Contents(DataFolder & "fact_cancellations.parquet"))
in
    Source
