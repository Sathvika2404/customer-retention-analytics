"""KPI reconciliation for the native Power BI report: DAX vs SQL/Python.

    python python/make_reconciliation_checklist.py     # writes checks.json (+ the checklist)

1. Computes each expected value with SQL against build/retention.duckdb (run_pipeline.py first).
2. Writes powerbi/reconciliation/checks.json: one DAX query per check.
3. powerbi/reconciliation/run_checks.ps1 runs those queries against the open report and writes
   results.csv. Run this script again afterwards to fill the Pass column and the sign-off.
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[1]
REC = REPO / "powerbi" / "reconciliation"
OUT_MD = REPO / "powerbi" / "KPI_RECONCILIATION_CHECKLIST.md"


def yr(y):
    return f"dim_date[year] = {y}"


def ym(s):
    return f'dim_date[year_month] = "{s}"'


RET = ("SELECT SUM(active_customers)::DOUBLE / SUM(cohort_size) FROM a02_cohort_retention "
       "WHERE NOT is_left_censored AND NOT is_partial_month AND months_since = {k}")
SEG = "dim_customer[rfm_segment]"

# label, measure, DAX filters, SQL returning one value, kind
CHECKS = [
    ("Revenue, all data", "Revenue", [], "SELECT SUM(revenue) FROM fact_sales", "gbp"),
    ("Revenue 2010", "Revenue", [yr(2010)], "SELECT SUM(revenue) FROM fact_sales WHERE year(invoice_date)=2010", "gbp"),
    ("Revenue 2011 (to 9 Dec)", "Revenue", [yr(2011)],
     "SELECT SUM(revenue) FROM fact_sales WHERE year(invoice_date)=2011", "gbp"),
    ("Revenue YoY % 2011 (same period)", "Revenue YoY %", [yr(2011)],
     "SELECT SUM(revenue) FILTER (WHERE year(invoice_date)=2011) / SUM(revenue) FILTER "
     "(WHERE invoice_date BETWEEN DATE '2010-01-01' AND DATE '2010-12-09') - 1 FROM fact_sales", "pct"),
    ("Orders 2010", "Orders", [yr(2010)],
     "SELECT COUNT(DISTINCT invoice) FROM fact_sales WHERE year(invoice_date)=2010", "count"),
    ("Active Customers 2011", "Active Customers", [yr(2011)],
     "SELECT COUNT(DISTINCT customer_id) FROM fact_sales WHERE year(invoice_date)=2011", "count"),
    ("Average Order Value 2011", "Average Order Value", [yr(2011)],
     "SELECT SUM(revenue)/COUNT(DISTINCT invoice) FROM fact_sales WHERE year(invoice_date)=2011", "gbp"),
    ("Guest Revenue Share, all data", "Guest Revenue Share", [],
     "SELECT SUM(revenue) FILTER (WHERE customer_id IS NULL)/SUM(revenue) FROM fact_sales", "pct"),
    ("Revenue, United Kingdom", "Revenue", ['fact_sales[country] = "United Kingdom"'],
     "SELECT SUM(revenue) FROM fact_sales WHERE country='United Kingdom'", "gbp"),
    ("New Customers 2010", "New Customers", [yr(2010)],
     "SELECT COUNT(*) FROM dim_customer WHERE year(first_purchase_date)=2010", "count"),
    ("New Customers Mar 2011", "New Customers", [ym("2011-03")],
     "SELECT new_customers FROM a01_monthly_kpis WHERE month = DATE '2011-03-01'", "count"),
    ("Returning Customers Nov 2011", "Returning Customers", [ym("2011-11")],
     "SELECT returning_customers FROM a01_monthly_kpis WHERE month = DATE '2011-11-01'", "count"),
    ("Cancelled Value, all data", "Cancelled Value", [], "SELECT SUM(cancelled_amount) FROM fact_cancellations", "gbp"),
    ("Customers", "Customers", [], "SELECT COUNT(*) FROM dim_customer", "count"),
    ("Repeat Customer Rate", "Repeat Customer Rate", [],
     "SELECT AVG((lifetime_orders > 1)::INT) FROM dim_customer", "pct"),
    ("Net Customer Revenue", "Net Customer Revenue", [], "SELECT SUM(lifetime_revenue) FROM dim_customer", "gbp"),
    ("Segment Customers (active 365 days)", "Segment Customers", [], "SELECT COUNT(*) FROM a04_rfm_segments", "count"),
    ("Segment Net Revenue 365, all", "Segment Net Revenue 365", [], "SELECT SUM(monetary) FROM a04_rfm_segments", "gbp"),
    ("Segment Revenue Share, Champions", "Segment Revenue Share", [f'{SEG} = "1 Champions"'],
     "SELECT revenue_share FROM a05_segment_summary WHERE segment='1 Champions'", "pct6"),
    ("Segment Customers, At risk", "Segment Customers", [f'{SEG} = "4 At risk"'],
     "SELECT customers FROM a05_segment_summary WHERE segment='4 At risk'", "count"),
    ("Retention M1", "Retention M1", [], RET.format(k=1), "pct"),
    ("Retention M3", "Retention M3", [], RET.format(k=3), "pct"),
    ("Retention M6", "Retention M6", [], RET.format(k=6), "pct"),
    ("Retention M12", "Retention M12", [], RET.format(k=12), "pct"),
    ("Scored Customers", "Scored Customers", [], "SELECT COUNT(*) FROM churn_scores", "count"),
    ("High Risk Customers", "High Risk Customers", [],
     "SELECT COUNT(*) FROM churn_scores WHERE risk_band='High (>60%)'", "count"),
    ("Revenue at Risk (estimate), all", "Revenue at Risk (estimate)", [],
     "SELECT SUM(revenue_at_risk_estimate) FROM churn_scores", "gbp"),
    ("Average Churn Probability", "Average Churn Probability", [],
     "SELECT AVG(churn_probability) FROM churn_scores", "pct"),
    ("ROC AUC, logistic regression", "ROC AUC", ['CONTAINSSTRING(model_performance[model], "M1")'],
     "SELECT roc_auc FROM model_performance WHERE model LIKE 'M1%'", "pct"),
    ("ROC AUC, RFM baseline", "ROC AUC", ['CONTAINSSTRING(model_performance[model], "B2")'],
     "SELECT roc_auc FROM model_performance WHERE model LIKE 'B2%'", "pct"),
]
TOL = {"gbp": 0.01, "pct": 1e-9, "pct6": 1e-6, "count": 0}
SHOW = {"gbp": lambda v: f"£{v:,.2f}", "pct": lambda v: f"{v:.4%}", "pct6": lambda v: f"{v:.4%}",
        "count": lambda v: f"{v:,.0f}"}


def main():
    os.chdir(REPO)
    con = duckdb.connect(str(REPO / "build" / "retention.duckdb"), read_only=True)
    checks = []
    for i, (label, measure, filters, sql, kind) in enumerate(CHECKS, start=1):
        exp = float(con.execute(sql).fetchone()[0])
        args = "".join(f", {f}" for f in filters)
        checks.append({"id": f"C{i:02d}", "label": label, "measure": measure, "expected": exp,
                       "tolerance": TOL[kind], "kind": kind,
                       "dax": f'EVALUATE ROW("v", CALCULATE([{measure}]{args}))'})
    REC.mkdir(parents=True, exist_ok=True)
    (REC / "checks.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")

    results, run_at, version = {}, None, None
    res_path = REC / "results.csv"
    if res_path.exists():
        with res_path.open(encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                results[r["id"]] = r
                run_at, version = r["run_at"], r["pbi_version"]

    lines = ["# KPI reconciliation checklist: Power BI (DAX) vs SQL / Python", "",
             "Each row runs one DAX query against the native report (`powerbi/RetentionChurn/`) and compares it",
             "with the same figure computed in SQL (`build/retention.duckdb`) or by `python/churn_model.py`.", "",
             "How to run it:", "",
             "1. `python python/run_pipeline.py`, then `python python/make_reconciliation_checklist.py`.",
             "2. Open `powerbi/RetentionChurn/RetentionChurn.pbip` in Power BI Desktop and click **Refresh**.",
             "3. `powershell -ExecutionPolicy Bypass -File powerbi\\reconciliation\\run_checks.ps1`",
             "4. `python python/make_reconciliation_checklist.py` again to fill the Pass column.", "",
             "Tolerance: £0.01 for amounts, exact for counts, 1e-9 for ratios (1e-6 where the SQL table rounds to 6 dp).",
             "", "| ID | Check | Measure | Expected (SQL) | Power BI (DAX) | Pass |", "|---|---|---|---|---|---|"]
    passed = 0
    for c in checks:
        r = results.get(c["id"])
        got, ok = "not run", ""
        if r and r["value"] != "":
            v = float(r["value"])
            got = SHOW[c["kind"]](v)
            okb = abs(v - c["expected"]) <= c["tolerance"] + 1e-12
            ok = "✅" if okb else "❌"
            passed += okb
        elif r:
            got, ok = f"error: {r['error'][:60]}", "❌"
        lines.append(f"| {c['id']} | {c['label']} | {c['measure']} | {SHOW[c['kind']](c['expected'])} | {got} | {ok} |")
    lines += ["", "## Sign-off", ""]
    lines.append(f"**{passed}/{len(checks)} checks passed** on {run_at}, Power BI Desktop {version}."
                 if results else "Not run yet.")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(checks)} checks; passed {passed}" + ("" if results else " (no results.csv yet)"))


if __name__ == "__main__":
    main()
