// model_performance: source data/processed/model_performance.parquet (column types are preserved from Parquet)
let
    Source = Parquet.Document(File.Contents(DataFolder & "model_performance.parquet"))
in
    Source
