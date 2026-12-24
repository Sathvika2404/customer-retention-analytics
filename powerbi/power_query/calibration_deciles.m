// calibration_deciles: source data/processed/calibration_deciles.parquet (column types are preserved from Parquet)
let
    Source = Parquet.Document(File.Contents(DataFolder & "calibration_deciles.parquet"))
in
    Source
