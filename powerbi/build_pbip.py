"""Generate the native Power BI Project for the customer retention and churn report.

    python powerbi/build_pbip.py            # writes powerbi/RetentionChurn/

Sources of truth (edit these, then regenerate):
  * powerbi/power_query/*.m   Power Query (M) for each table
  * powerbi/measures.dax      DAX measure library
  * powerbi/theme.json        report theme
Open powerbi/RetentionChurn/RetentionChurn.pbip in Power BI Desktop, then Home > Refresh.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from pbip_lib import (C, M, Column, Measure, Model, Page, Report, Table, color, in_filter, lit,  # noqa: E402
                      page_filter, parse_dax_library, textbox, uid, visual, write_project)

NAME = "RetentionChurn"
OUT = HERE / NAME
DATA = REPO / "data" / "processed"
MS = "_Measures"
NAVY, MUTED = "#0B1F3A", "#5B6B82"

GBP = "£#,0;(£#,0);£#,0"
GBP2 = "£#,0.00;(£#,0.00);£#,0.00"
SHARE = "0.0%"
PCT = "+0.0%;-0.0%;0.0%"
INT = "#,0"
DEC3 = "0.000"

TABLES = ["fact_sales", "fact_cancellations", "dim_date", "dim_product", "dim_customer", "cohort_retention",
          "model_performance", "churn_by_frequency_band", "calibration_deciles"]
HIDDEN = {"fact_sales": {"line_id", "stock_code", "invoice_date"}, "fact_cancellations": {"line_id", "stock_code", "invoice_date", "customer_id"},
          "dim_date": {"date_key", "year_month_number", "month_number"},
          "dim_customer": {"risk_band_order"}, "churn_by_frequency_band": {"band_order"}}
SUM_COLS = {("fact_sales", "revenue"), ("fact_sales", "quantity"), ("fact_cancellations", "cancelled_amount")}
SORT_BY = {("dim_date", "year_month"): "year_month_number", ("dim_date", "month_short"): "month_number",
           ("dim_customer", "risk_band"): "risk_band_order",
           ("churn_by_frequency_band", "orders_365_band"): "band_order"}
MONEY_COLS = {"unit_price", "revenue", "cancelled_amount", "median_unit_price", "lifetime_gross_revenue",
              "lifetime_cancelled", "lifetime_revenue", "net_revenue_365", "revenue_at_risk_estimate"}
EXTRA = {"fact_sales": [("customer_type", "string")]}


def measure_format(name: str) -> str | None:
    if name == "Last Sales Date":
        return "yyyy-mm-dd"
    if name in ("ROC AUC", "PR AUC"):
        return DEC3
    if name == "Lift Top 20%":
        return "0.00x"
    if name == "Revenue YoY %":
        return PCT
    if any(k in name for k in ("Rate", "Share", "Retention", "Probability", "Churn")):
        return SHARE
    if name in ("Orders", "Active Customers", "Active Customers PY", "New Customers", "Returning Customers",
                "Customers", "Segment Customers", "Scored Customers", "High Risk Customers"):
        return INT
    if name in ("Average Order Value", "Net Revenue per Customer"):
        return GBP2
    return GBP


def arrow_type(t) -> str:
    s = str(t)
    if s.startswith(("int", "uint")):
        return "int64"
    if s.startswith(("decimal", "double", "float")):
        return "double"
    if s.startswith("date"):
        return "dateTime"
    if s == "bool":
        return "boolean"
    return "string"


# ----------------------------------------------------------------------------- model
def build_model() -> Model:
    model = Model(NAME)
    model.expressions.append((
        "DataFolder",
        f'"{DATA}\\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        "Folder holding the processed Parquet files (ends with a backslash)."))
    for t in TABLES:
        schema = pq.read_schema(DATA / f"{t}.parquet")
        cols = []
        for n, typ in zip(schema.names, schema.types):
            dt = arrow_type(typ)
            fmt = GBP2 if n in MONEY_COLS else ("yyyy-mm-dd" if dt == "dateTime" else None)
            if n in ("retention_rate", "churn_probability", "churn_rate", "ci_low", "ci_high", "mean_predicted",
                     "observed_churn"):
                fmt = SHARE
            cols.append(Column(n, dt, hidden=n in HIDDEN.get(t, set()),
                               summarize="sum" if (t, n) in SUM_COLS else "none", fmt=fmt,
                               sort_by=SORT_BY.get((t, n)), key=(t == "dim_date" and n == "date")))
        for n, dt in EXTRA.get(t, []):
            cols.append(Column(n, dt))
        m = (HERE / "power_query" / f"{t}.m").read_text(encoding="utf-8")
        model.tables.append(Table(t, cols, m, date_table=(t == "dim_date")))

    measures = [Measure(x["name"], x["expr"], fmt=measure_format(x["name"]), folder=x["folder"])
                for x in parse_dax_library(HERE / "measures.dax")]
    model.tables.append(Table(
        MS, [Column("Placeholder", "string", hidden=True)],
        'let\n    Source = #table(type table [Placeholder = text], {})\nin\n    Source',
        measures=measures, description="Home table for every report measure (see powerbi/measures.dax)."))
    model.relationships += [
        ("fact_sales", "invoice_date", "dim_date", "date"),
        ("fact_sales", "customer_id", "dim_customer", "customer_id"),
        ("fact_sales", "stock_code", "dim_product", "stock_code"),
        ("fact_cancellations", "invoice_date", "dim_date", "date"),
        ("fact_cancellations", "customer_id", "dim_customer", "customer_id"),
    ]
    return model


# ----------------------------------------------------------------------------- report helpers
W, H, PAD, GAP = 1280, 720, 24, 12
H1 = {"fontWeight": "bold", "fontSize": "20pt", "color": NAVY, "fontFamily": "Segoe UI Semibold"}
SUB = {"fontSize": "11pt", "color": MUTED}
BODY = {"fontSize": "10.5pt", "color": NAVY}
BOLD = {"fontSize": "10.5pt", "color": NAVY, "fontWeight": "bold"}
NOTE = {"fontSize": "8.5pt", "color": MUTED, "fontStyle": "italic"}
FOOTER = ("Source: Online Retail II (Chen, 2012), UCI Machine Learning Repository, CC BY 4.0. UK online gift "
          "wholesaler, Dec 2009 – 9 Dec 2011; GBP. Built by Sathvika Bolishetty.")


def slicer(x, y, w, h, field, label, selected=None, z=0, mode="Dropdown"):
    objects = {"data": [{"properties": {"mode": lit(mode)}}],
               "header": [{"properties": {"show": lit(True), "text": lit(label), "fontColor": color(MUTED)}}]}
    if selected:
        objects["general"] = [{"properties": {"filter": {"filter": in_filter(field[1], field[2], selected)}}}]
    return visual("slicer", x, y, w, h, roles={"Values": [field]}, objects=objects, z=z, sync_group=label,
                  alt=f"{label} filter",
                  container={"border": [{"properties": {"show": lit(False)}}],
                             "background": [{"properties": {"show": lit(False)}}]})


def header(page: Page, title: str, question: str, slicers=()):
    page.add(textbox(PAD, 10, 860, 64, [[(title, H1)], [(question, SUB)]], z=1))
    out = {}
    x = W - PAD
    for key, field, label, sel in reversed(slicers):
        x -= 180
        out[key] = page.add(slicer(x, 14, 180, 60, field, label, sel, z=2 + len(out)))
        x -= GAP
    page.add(textbox(PAD, H - 26, W - 2 * PAD, 22, [[(FOOTER, NOTE)]], z=99))
    return out


def thousands():
    return {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1000D"}}},
            "labelPrecision": {"expr": {"Literal": {"Value": "0L"}}}}


def millions():
    return {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1000000D"}}},
            "labelPrecision": {"expr": {"Literal": {"Value": "2L"}}}}


def card(x, y, w, h, measure, label, *, z=0, size=21, units=None):
    props = {"color": color(NAVY), "fontSize": lit(float(size))}
    if units == "M":
        props |= millions()
    elif units == "K":
        props |= thousands()
    objects = {"labels": [{"properties": props}], "categoryLabels": [{"properties": {"show": lit(False)}}]}
    return visual("card", x, y, w, h, roles={"Values": [M(MS, measure)]}, objects=objects, z=z,
                  title=label, alt=f"{label} KPI card")


def kpi_row(page: Page, y: int, tiles, h=100):
    n = len(tiles)
    w = (W - 2 * PAD - (n - 1) * GAP) // n
    out = []
    for i, t in enumerate(tiles):
        m, lab = t[0], t[1]
        units = t[2] if len(t) > 2 else None
        out.append(page.add(card(PAD + i * (w + GAP), y, w, h, m, lab, z=10 + i, units=units)))
    return out


def labels(units=None):
    props = {"show": lit(True)}
    if units == "K":
        props |= thousands()
    elif units == "M":
        props |= millions()
    return {"labels": [{"properties": props}]}


def bool_filter(entity, prop, value, name):
    return page_filter(entity, prop, [value], name=uid(name))


# ----------------------------------------------------------------------------- pages
def build_report() -> Report:
    rep = Report(NAME, HERE / "theme.json", HERE / "_pbip_assets" / "Fluent2-CY26SU12.json")
    year = ("year", C("dim_date", "year"), "Year", None)

    # 1 ---------------------------------------------------------------- Executive overview
    p = Page("Executive Overview")
    header(p, "Customer Retention: Executive Overview",
           "How much revenue comes from returning customers, and how many customers are we keeping?", (year,))
    kpi_row(p, 84, [("Revenue", "Revenue (gross)", "M"), ("Orders", "Orders"),
                    ("Active Customers", "Active customers"), ("Average Order Value", "Average order value"),
                    ("Repeat Customer Rate", "Repeat customers"),
                    ("Guest Revenue Share", "Guest revenue share")])
    p.add(visual("lineChart", PAD, 196, 610, 290, z=40,
                 roles={"Category": [C("dim_date", "year_month")], "Y": [M(MS, "Revenue")]},
                 sort=(C("dim_date", "year_month"), "Ascending"),
                 title="Monthly revenue (Dec 2011 is partial: data ends 9 Dec)",
                 alt="Line chart of monthly revenue"))
    p.add(visual("columnChart", 646, 196, 610, 290, z=41,
                 roles={"Category": [C("dim_date", "year_month")],
                        "Y": [M(MS, "Returning Customers"), M(MS, "New Customers")]},
                 sort=(C("dim_date", "year_month"), "Ascending"),
                 title="Active customers per month: returning vs new",
                 alt="Stacked columns of returning and new customers per month"))
    p.add(textbox(PAD, 498, W - 2 * PAD, 190, [
        [("Key findings (validated against SQL and Python)", BOLD)],
        [("1. Retention is the business: 81% of repeat orders arrive within 90 days, yet only 21% of new customers "
          "order again in their first month after acquisition, and 18% are still active in month 12.", BODY)],
        [("2. Customers who place a second order within 90 days spend 3.1× more in their first year "
          "(£2,539 vs £817 on average). Converting the first-time buyer is the highest-value moment.", BODY)],
        [("3. Value is concentrated: the top 10% of customers produce 63% of net revenue, and the "
          "Champions segment (26% of active customers) produces 68% of last-12-month revenue.", BODY)],
        [("4. The churn model ranks customers well (ROC AUC 0.77) but is statistically tied with a simple RFM "
          "score; RFM is the practical choice for weekly retention lists.", BODY)],
        [("The year slicer filters cards and charts. Churn = no order in the next 90 days (inferred, "
          "not a cancelled contract).", NOTE)],
    ], z=43, bg="#FFFFFF"))
    rep.pages.append(p)

    # 2 ---------------------------------------------------------------- Cohort retention
    cf = [bool_filter("cohort_retention", "is_left_censored", False, "coh-lc"),
          bool_filter("cohort_retention", "is_partial_month", False, "coh-pm")]
    p = Page("Cohort Retention", filters=cf)
    header(p, "Cohort Retention", "Of the customers acquired each month, what share ordered again k months later?")
    kpi_row(p, 84, [("Retention M1", "Month 1 retention"), ("Retention M3", "Month 3 retention"),
                    ("Retention M6", "Month 6 retention"), ("Retention M12", "Month 12 retention")])
    p.add(visual("pivotTable", PAD, 196, 820, 470, z=40,
                 roles={"Rows": [C("cohort_retention", "cohort_month")],
                        "Columns": [C("cohort_retention", "months_since")],
                        "Values": [M(MS, "Retention Rate")]},
                 objects={"values": [{"properties": {"backColor": {"solid": {"color": {"expr": {
                     "FillRule": {"Input": {"Measure": {"Expression": {"SourceRef": {"Entity": MS}},
                                                        "Property": "Retention Rate"}},
                                  "FillRule": {"linearGradient2": {
                                      "min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}},
                                      "max": {"color": {"Literal": {"Value": "'#5B8BD0'"}}},
                                      "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
                                     "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                                  "metadata": f"{MS}.Retention Rate"}}],
                          "subTotals": [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}]},
                 filters=[page_filter("cohort_retention", "months_since", list(range(1, 25)), name=uid("coh-k"))],
                 title="Retention by acquisition cohort (rows) and months since first order (columns)",
                 alt="Cohort retention heat map"))
    p.add(visual("lineChart", 856, 196, 400, 300, z=41,
                 roles={"Category": [C("cohort_retention", "months_since")], "Y": [M(MS, "Retention Rate")]},
                 sort=(C("cohort_retention", "months_since"), "Ascending"),
                 title="Average retention curve (all cohorts, customer-weighted)",
                 alt="Line chart of retention by months since first order"))
    p.add(textbox(856, 508, 400, 158, [
        [("Reading the curve", BOLD)],
        [("Retention drops to about 21% after the first month and then stays roughly flat: customers who come back "
          "once tend to stay. Retention also rises in months that land in Sep–Nov (Christmas buying).", BODY)],
        [("The 2009-12 cohort is excluded: it holds every customer already trading when the data starts.", NOTE)],
    ], z=42))
    rep.pages.append(p)

    # 3 ---------------------------------------------------------------- Customer segments (RFM)
    p = Page("Customer Segments",
             filters=[page_filter("dim_customer", "rfm_segment", ["1 Champions", "2 Loyal", "3 New or promising",
                                                                   "4 At risk", "5 Needs attention", "6 Hibernating"],
                                  name=uid("seg-active"))])
    header(p, "Customer Segments (RFM)", "Who are our best customers, and who is slipping away? (last 365 days, net of cancellations)")
    kpi_row(p, 84, [("Segment Customers", "Customers active in last 365 days"),
                    ("Segment Net Revenue 365", "Net revenue, last 365 days", "M"),
                    ("Net Revenue per Customer", "Net revenue per customer (lifetime)"),
                    ("Repeat Customer Rate", "Repeat customer rate")])
    p.add(visual("clusteredBarChart", PAD, 196, 610, 330, z=40,
                 roles={"Category": [C("dim_customer", "rfm_segment")],
                        "Y": [M(MS, "Segment Customer Share"), M(MS, "Segment Revenue Share")]},
                 sort=(C("dim_customer", "rfm_segment"), "Ascending"), objects=labels(),
                 title="Share of customers vs share of revenue, by segment",
                 alt="Bar chart comparing customer share and revenue share by RFM segment"))
    p.add(visual("tableEx", 646, 196, 610, 330, z=41,
                 roles={"Values": [C("dim_customer", "rfm_segment"), M(MS, "Segment Customers"),
                                   M(MS, "Segment Net Revenue 365"),
                                   M(MS, "Average Churn Probability"), M(MS, "Revenue at Risk (estimate)")]},
                 sort=(C("dim_customer", "rfm_segment"), "Ascending"),
                 title="Segment detail (churn probability and revenue at risk are model estimates)",
                 alt="Table of segment metrics"))
    p.add(textbox(PAD, 540, W - 2 * PAD, 140, [
        [("Segment rules (quintile scores 1–5, 5 = best)", BOLD)],
        [("Champions: R ≥ 4 and F ≥ 4 · Loyal: R ≥ 3 and F ≥ 3 · New or promising: R ≥ 4, F ≤ 2 · "
          "At risk: R ≤ 2 and F ≥ 3 · Needs attention: R = 3 · Hibernating: the rest.", BODY)],
        [("At risk is the segment to act on first: 645 customers who used to order often (3.3 orders on average) "
          "but haven't ordered for a median 121 days, worth £0.80M in the last year.", BODY)],
        [("Right-click a customer anywhere in the report and choose Drill through → Customer Detail.", NOTE)],
    ], z=42))
    rep.pages.append(p)

    # 4 ---------------------------------------------------------------- Churn risk
    scored = [page_filter("dim_customer", "risk_band", ["High (>60%)", "Medium (30-60%)", "Low (<30%)"],
                          name=uid("risk-scored"))]
    p = Page("Churn Risk", filters=scored)
    header(p, "Churn Risk", "Which active customers are least likely to order in the next 90 days? (scored 9 Dec 2011)")
    kpi_row(p, 84, [("Scored Customers", "Customers scored"), ("High Risk Customers", "High risk (>60%)"),
                    ("High Risk Share", "High-risk share"),
                    ("Revenue at Risk (estimate)", "Revenue at risk (est.)", "K")])
    p.add(visual("clusteredColumnChart", PAD, 196, 400, 230, z=40,
                 roles={"Category": [C("dim_customer", "risk_band")], "Y": [M(MS, "Customers")]},
                 sort=(C("dim_customer", "risk_band"), "Ascending"), objects=labels(),
                 title="Customers by risk band", alt="Customers by churn risk band"))
    p.add(visual("clusteredColumnChart", 436, 196, 400, 230, z=41,
                 roles={"Category": [C("churn_by_frequency_band", "orders_365_band")],
                        "Y": [M(MS, "Observed Churn Rate")]},
                 sort=(C("churn_by_frequency_band", "orders_365_band"), "Ascending"), objects=labels(),
                 title="Observed churn by orders in prior year (test window)",
                 alt="Observed churn rate by number of orders in the previous 365 days"))
    p.add(visual("clusteredBarChart", 848, 196, 408, 230, z=42,
                 roles={"Category": [C("dim_customer", "rfm_segment")], "Y": [M(MS, "Revenue at Risk (estimate)")]},
                 sort=(M(MS, "Revenue at Risk (estimate)"), "Descending"), objects=labels("K"),
                 title="Revenue at risk by segment (estimate)", alt="Estimated revenue at risk by segment"))
    p.add(visual("tableEx", PAD, 438, W - 2 * PAD, 250, z=43,
                 roles={"Values": [C("dim_customer", "customer_id"), C("dim_customer", "country"),
                                   C("dim_customer", "rfm_segment"), C("dim_customer", "recency_days_at_end"),
                                   C("dim_customer", "orders_365"), C("dim_customer", "net_revenue_365"),
                                   C("dim_customer", "churn_probability"),
                                   C("dim_customer", "revenue_at_risk_estimate")]},
                 sort=(C("dim_customer", "revenue_at_risk_estimate"), "Descending"),
                 title="Retention call list: highest estimated revenue at risk first",
                 alt="Customer list sorted by revenue at risk"))
    rep.pages.append(p)

    # 5 ---------------------------------------------------------------- Model evaluation
    p = Page("Model Evaluation")
    header(p, "Model Evaluation", "Does the model beat simple rules on data it has never seen?")
    p.add(visual("clusteredBarChart", PAD, 84, 610, 250, z=40,
                 roles={"Category": [C("model_performance", "model")], "Y": [M(MS, "ROC AUC"), M(MS, "PR AUC")]},
                 sort=(C("model_performance", "model"), "Ascending"), objects=labels(),
                 title="Test-set ranking quality (snapshot 1 Sep 2011, 4,319 customers)",
                 alt="ROC AUC and PR AUC by model"))
    p.add(visual("tableEx", 646, 84, 610, 250, z=41,
                 roles={"Values": [C("model_performance", "model"), M(MS, "ROC AUC"), M(MS, "PR AUC"),
                                   M(MS, "Lift Top 20%")]},
                 sort=(C("model_performance", "model"), "Ascending"),
                 objects={"total": [{"properties": {"totals": lit(False)}}]},
                 title="Model comparison (B = baseline, M = model)", alt="Model comparison table"))
    p.add(visual("lineChart", PAD, 346, 610, 320, z=42,
                 roles={"Category": [C("calibration_deciles", "decile")],
                        "Y": [M(MS, "Predicted Churn (decile)"), M(MS, "Observed Churn (decile)")]},
                 sort=(C("calibration_deciles", "decile"), "Ascending"),
                 title="Calibration: predicted vs observed churn by risk decile (logistic regression)",
                 alt="Predicted and observed churn by decile"))
    p.add(textbox(646, 346, 610, 320, [
        [("How the model was tested", BOLD)],
        [("Churn = no order in the 90 days after a snapshot, for customers who ordered in the 365 days before it. "
          "Features use only data up to the snapshot; labels use only the 90 days after.", BODY)],
        [("Trained on 7 monthly snapshots (Dec 2010 – Jun 2011), tuned on the last of them, tested once on "
          "1 Sep 2011, whose label window starts after every training label window ends.", BODY)],
        [("Result: logistic regression beats the recency rule by 0.05–0.07 AUC (95% bootstrap CI) but is "
          "statistically tied with the RFM score (−0.002 to +0.007). Gradient boosting overfit and did worse.", BODY)],
        [("Predictions run above observed churn because the test window (Sep–Nov) is peak season. Use scores "
          "to rank customers, not as exact probabilities.", BODY)],
    ], z=43))
    rep.pages.append(p)

    # 6 ---------------------------------------------------------------- Customer detail (drill-through)
    p = Page("Customer Detail", drillthrough=("dim_customer", "customer_id"))
    header(p, "Customer Detail", "Drill-through: right-click a customer on another page.")
    kpi_row(p, 84, [("Revenue", "Gross purchases"), ("Cancelled Value", "Cancelled"),
                    ("Net Customer Revenue", "Net revenue"), ("Orders", "Orders"),
                    ("Average Order Value", "Average order value"), ("Average Churn Probability", "Churn probability")])
    p.add(visual("clusteredColumnChart", PAD, 196, 820, 300, z=40,
                 roles={"Category": [C("dim_date", "year_month")], "Y": [M(MS, "Revenue")]},
                 sort=(C("dim_date", "year_month"), "Ascending"),
                 title="Monthly purchases", alt="Monthly purchases for the selected customer"))
    p.add(visual("tableEx", 856, 196, 400, 470, z=41,
                 roles={"Values": [C("dim_product", "product_description"), M(MS, "Revenue")]},
                 sort=(M(MS, "Revenue"), "Descending"),
                 title="Products bought", alt="Products bought by the selected customer"))
    p.add(visual("tableEx", PAD, 508, 820, 158, z=42,
                 roles={"Values": [C("dim_customer", "customer_id"), C("dim_customer", "country"),
                                   C("dim_customer", "first_purchase_date"), C("dim_customer", "last_purchase_date"),
                                   C("dim_customer", "rfm_segment"), C("dim_customer", "risk_band")]},
                 title="Customer profile", alt="Customer profile"))
    rep.pages.append(p)

    # 7 ---------------------------------------------------------------- QA (hidden)
    p = Page("QA - Reconciliation", hidden=True)
    header(p, "QA – Reconciliation", "Compare with powerbi/KPI_RECONCILIATION_CHECKLIST.md (hidden page).")
    p.add(visual("tableEx", PAD, 84, W - 2 * PAD, 300, z=40,
                 roles={"Values": [C("dim_date", "year"), M(MS, "Revenue"), M(MS, "Orders"),
                                   M(MS, "Active Customers"), M(MS, "New Customers"), M(MS, "Average Order Value"),
                                   M(MS, "Guest Revenue Share"), M(MS, "Revenue YoY %")]},
                 sort=(C("dim_date", "year"), "Ascending"),
                 title="Yearly KPIs (compare with outputs/tables/a01_monthly_kpis.csv)", alt="Yearly KPI table"))
    p.add(visual("tableEx", PAD, 396, W - 2 * PAD, 270, z=41,
                 roles={"Values": [C("dim_customer", "rfm_segment"), M(MS, "Customers"),
                                   M(MS, "Segment Net Revenue 365"), M(MS, "Scored Customers"),
                                   M(MS, "Revenue at Risk (estimate)")]},
                 sort=(C("dim_customer", "rfm_segment"), "Ascending"),
                 title="Segments (compare with outputs/tables/a05_segment_summary.csv)", alt="Segment check table"))
    rep.pages.append(p)
    return rep


def main():
    write_project(OUT, NAME)
    build_model().write(OUT)
    build_report().write(OUT)
    print(f"Wrote {OUT / (NAME + '.pbip')}")


if __name__ == "__main__":
    main()
