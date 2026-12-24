"""Run the customer retention analytics pipeline end to end.

Steps
  1. data/raw/online_retail_ii.csv   (etl/download_data.py, SHA-256 in MANIFEST.json)
  2. sql/01_staging.sql              typed lines; sheet overlap and exact duplicates removed
  3. sql/02_model.sql                star schema + customer_orders
  4. sql/03_analysis/*.sql           one result table per business question
  5. sql/04_validation.sql           data-quality + reconciliation checks (fails the run on errors)
  6. python/churn_model.py           leakage-safe churn model, baselines, scored customers
  7. exports
       data/processed/*.parquet      star schema + churn scores for Power BI
       outputs/tables/*.csv          every analysis result
       outputs/results.json          headline metrics used by docs, website and the reconciliation checklist

Usage:  python python/run_pipeline.py
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"
DB_PATH = ROOT / "build" / "retention.duckdb"
# Power BI tables: name in data/processed -> query
MODEL_EXPORTS = {
    "fact_sales": "SELECT line_id, invoice, invoice_date, customer_id, stock_code, country, quantity, "
                  "CAST(unit_price AS DOUBLE) AS unit_price, CAST(revenue AS DOUBLE) AS revenue FROM fact_sales",
    "fact_cancellations": "SELECT line_id, invoice, invoice_date, customer_id, stock_code, quantity, "
                          "CAST(cancelled_amount AS DOUBLE) AS cancelled_amount FROM fact_cancellations",
    "dim_date": "SELECT * FROM dim_date",
    "dim_product": "SELECT stock_code, product_description, CAST(median_unit_price AS DOUBLE) AS median_unit_price "
                   "FROM dim_product",
    "dim_customer": "SELECT * FROM dim_customer_scored",
    "cohort_retention": "SELECT * FROM a02_cohort_retention",
    "model_performance": "SELECT * FROM model_performance",
    "churn_by_frequency_band": "SELECT * FROM churn_by_frequency_band",
    "calibration_deciles": "SELECT * FROM calibration_deciles",
}


def run_sql_file(con, path: Path) -> None:
    con.execute(path.read_text(encoding="utf-8").replace("{raw}", RAW.as_posix()))


def to_jsonable(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if hasattr(v, "item"):
        return v.item()
    return v


def table_records(con, name: str) -> list[dict]:
    rel = con.execute(f"SELECT * FROM {name}")
    cols = [d[0] for d in rel.description]
    return [{c: to_jsonable(v) for c, v in zip(cols, row)} for row in rel.fetchall()]


def build(db_path: Path = DB_PATH):
    if not (RAW / "online_retail_ii.csv").exists():
        sys.exit("Raw data missing. Run: python etl/download_data.py")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    run_sql_file(con, ROOT / "sql" / "01_staging.sql")
    run_sql_file(con, ROOT / "sql" / "02_model.sql")
    for f in sorted((ROOT / "sql" / "03_analysis").glob("a*.sql")):
        body = f.read_text(encoding="utf-8").strip().rstrip(";")
        con.execute(f"CREATE OR REPLACE TABLE {f.stem} AS {body}")
    run_sql_file(con, ROOT / "sql" / "04_validation.sql")
    return con


def export(con, model: dict) -> dict:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "tables").mkdir(parents=True, exist_ok=True)
    # Customer dimension enriched with the current RFM segment and churn score, for Power BI
    con.execute("""CREATE OR REPLACE TABLE dim_customer_scored AS
        SELECT c.customer_id, c.country, c.is_uk, c.first_purchase_date, c.last_purchase_date, c.cohort_month,
               c.lifetime_orders, CAST(c.lifetime_gross_revenue AS DOUBLE) AS lifetime_gross_revenue,
               CAST(c.lifetime_cancelled AS DOUBLE) AS lifetime_cancelled,
               CAST(c.lifetime_revenue AS DOUBLE) AS lifetime_revenue, c.recency_days_at_end,
               COALESCE(r.segment, '7 Inactive > 365 days') AS rfm_segment,
               r.r AS rfm_r, r.f AS rfm_f, r.m AS rfm_m, r.frequency AS orders_365,
               CAST(r.monetary AS DOUBLE) AS net_revenue_365,
               s.churn_probability, COALESCE(s.risk_band, 'Not scored (inactive > 365 days)') AS risk_band,
               CASE s.risk_band WHEN 'High (>60%)' THEN 1 WHEN 'Medium (30-60%)' THEN 2 WHEN 'Low (<30%)' THEN 3
                    ELSE 4 END AS risk_band_order,
               s.revenue_at_risk_estimate
        FROM dim_customer c
        LEFT JOIN a04_rfm_segments r USING (customer_id)
        LEFT JOIN churn_scores s USING (customer_id)""")
    for name, query in MODEL_EXPORTS.items():
        con.execute(f"COPY ({query}) TO '{(PROCESSED / (name + '.parquet')).as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    analysis = sorted(p.stem for p in (ROOT / "sql" / "03_analysis").glob("a*.sql")) + ["validation_results"]
    for t in analysis:
        if t == "a04_rfm_segments":
            continue  # customer-level; exported as Parquet
        con.execute(f"COPY {t} TO '{(OUTPUTS / 'tables' / (t + '.csv')).as_posix()}' (HEADER, DELIMITER ',')")

    one = lambda q: to_jsonable(con.execute(q).fetchone()[0])
    manifest = json.loads((RAW / "MANIFEST.json").read_text(encoding="utf-8"))
    results = {
        "generated_by": "python/run_pipeline.py",
        "source": "Chen, D. (2012). Online Retail II. UCI Machine Learning Repository. doi:10.24432/C5CG6D. CC BY 4.0",
        "downloaded_at": manifest["downloaded_at"],
        "data_profile": {
            "raw_rows": one("SELECT COUNT(*) FROM raw_lines"),
            "staged_rows": one("SELECT COUNT(*) FROM stg_lines"),
            "fact_sales_rows": one("SELECT COUNT(*) FROM fact_sales"),
            "customers": one("SELECT COUNT(*) FROM dim_customer"),
            "orders": one("SELECT COUNT(DISTINCT invoice) FROM fact_sales"),
            "known_customer_orders": one("SELECT COUNT(*) FROM customer_orders"),
            "products": one("SELECT COUNT(*) FROM dim_product"),
            "countries": one("SELECT COUNT(DISTINCT country) FROM dim_customer"),
            "revenue_total": one("SELECT SUM(revenue) FROM fact_sales"),
            "revenue_known_customers": one("SELECT SUM(revenue) FROM fact_sales WHERE customer_id IS NOT NULL"),
            "first_date": one("SELECT MIN(invoice_date) FROM fact_sales"),
            "last_date": one("SELECT MAX(invoice_date) FROM fact_sales"),
        },
        "monthly": table_records(con, "a01_monthly_kpis"),
        "cohort_retention_m1_m3_m6_m12": table_records(con, """(
            SELECT months_since, ROUND(SUM(active_customers) / SUM(cohort_size), 6) AS weighted_retention,
                   COUNT(*) AS cohorts
            FROM a02_cohort_retention
            WHERE NOT is_left_censored AND NOT is_partial_month AND months_since IN (1, 3, 6, 12)
            GROUP BY 1 ORDER BY 1)"""),
        "interpurchase": table_records(con, "a03_interpurchase_time"),
        "segments": table_records(con, "a05_segment_summary"),
        "customer_value_by_early_repeat": table_records(con, "a06_customer_value"),
        "value_concentration": table_records(con, "a07_value_concentration"),
        "countries_top10": table_records(con, "(SELECT * FROM a08_country_summary LIMIT 10)"),
        "risk_bands": table_records(con, """(
            SELECT risk_band, COUNT(*) AS customers, ROUND(SUM(revenue_365), 2) AS revenue_365,
                   ROUND(SUM(revenue_at_risk_estimate), 2) AS revenue_at_risk_estimate
            FROM churn_scores GROUP BY 1 ORDER BY 1)"""),
        "model": model,
        "validation": table_records(con, "validation_results"),
    }
    (OUTPUTS / "results.json").write_text(json.dumps(results, indent=2, default=to_jsonable), encoding="utf-8")
    return results


def main() -> int:
    sys.path.insert(0, str(ROOT / "python"))
    from churn_model import run as run_model
    con = build()
    model = run_model(con)
    results = export(con, model)
    errors = [v for v in results["validation"] if v["severity"] == "error" and v["failures"] != 0]
    warns = [v for v in results["validation"] if v["severity"] == "warn" and v["failures"] != 0]
    for v in results["validation"]:
        mark = "PASS" if v["failures"] == 0 else ("WARN" if v["severity"] == "warn" else "FAIL")
        print(f"  [{mark}] {v['check_name']}: {v['failures']}")
    print(f"Validation: {len(results['validation']) - len(errors) - len(warns)} passed, "
          f"{len(warns)} warnings (documented), {len(errors)} errors")
    for p in model["performance"]:
        print(f"  {p['model']:<55} AUC {p['roc_auc']:.3f}  PR-AUC {p['pr_auc']:.3f}  lift@20% {p['lift_top20']:.2f}")
    con.close()
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
