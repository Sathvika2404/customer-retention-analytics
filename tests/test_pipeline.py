"""Independent checks: recompute key figures from the raw CSV with pandas (no SQL) and compare with the pipeline.

Run after python/run_pipeline.py:  pytest -q
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "online_retail_ii.csv"
RESULTS = ROOT / "outputs" / "results.json"
NON_PRODUCT = {"POST", "DOT", "M", "C2", "C3", "D", "S", "B", "BANK CHARGES", "ADJUST", "ADJUST2",
               "AMAZONFEE", "CRUK", "GIFT", "TEST001", "TEST002"}


@pytest.fixture(scope="session")
def results():
    return json.loads(RESULTS.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def lines():
    df = pd.read_csv(RAW, dtype={"Invoice": str, "StockCode": str, "Customer ID": float},
                     parse_dates=["InvoiceDate"])
    df = df[~((df.source_sheet == "Year 2010-2011") & (df.InvoiceDate < "2010-12-10"))]
    cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
    df = df.drop_duplicates(subset=cols)
    df["StockCode"] = df.StockCode.str.strip().str.upper()
    df["non_product"] = df.StockCode.isin(NON_PRODUCT) | df.StockCode.str.startswith("GIFT_")
    return df


@pytest.fixture(scope="session")
def sales(lines):
    s = lines[~lines.Invoice.str.startswith(("C", "A")) & ~lines.non_product & (lines.Quantity > 0) & (lines.Price > 0)].copy()
    s["revenue"] = s.Quantity * s.Price
    return s


def test_staged_and_fact_counts(lines, sales, results):
    p = results["data_profile"]
    assert len(lines) == p["staged_rows"]
    assert len(sales) == p["fact_sales_rows"]
    assert sales.Invoice.nunique() == p["orders"]


def test_revenue_totals(sales, results):
    p = results["data_profile"]
    assert sales.revenue.sum() == pytest.approx(p["revenue_total"], abs=0.01)
    assert sales.loc[sales["Customer ID"].notna(), "revenue"].sum() == pytest.approx(p["revenue_known_customers"], abs=0.01)


def test_product_codes_case_insensitive_unique(results):
    import duckdb
    con = duckdb.connect(str(ROOT / "build" / "retention.duckdb"), read_only=True)
    n, u = con.execute("SELECT COUNT(*), COUNT(DISTINCT UPPER(stock_code)) FROM dim_product").fetchone()
    assert n == u


def test_customer_count(sales, results):
    assert sales["Customer ID"].nunique() == results["data_profile"]["customers"]


def test_interpurchase_share_within_90(sales, results):
    o = (sales[sales["Customer ID"].notna()].groupby(["Customer ID", "Invoice"]).InvoiceDate.min()
         .dt.normalize().reset_index().sort_values(["Customer ID", "InvoiceDate", "Invoice"]))
    gaps = o.groupby("Customer ID").InvoiceDate.diff().dt.days
    gaps = gaps[gaps > 0]
    assert len(gaps) == results["interpurchase"][0]["repeat_orders"]
    assert (gaps <= 90).mean() == pytest.approx(results["interpurchase"][0]["share_within_90"], abs=1e-6)


def test_month1_cohort_retention(sales, results):
    s = sales[sales["Customer ID"].notna()].copy()
    s["m"] = s.InvoiceDate.dt.to_period("M")
    first = s.groupby("Customer ID").m.min().rename("cohort")
    act = s[["Customer ID", "m"]].drop_duplicates().join(first, on="Customer ID")
    act["k"] = (act.m - act.cohort).apply(lambda x: x.n)
    valid = act[(act.cohort > pd.Period("2009-12", "M"))]
    sizes = first[first > pd.Period("2009-12", "M")].value_counts()
    k1 = valid[valid.k == 1].groupby("cohort").size()
    k1 = k1[k1.index + 1 <= pd.Period("2011-11", "M")]  # exclude cohorts whose month 1 is the partial Dec-2011
    expected = k1.sum() / sizes.loc[k1.index].sum()
    got = [r for r in results["cohort_retention_m1_m3_m6_m12"] if r["months_since"] == 1][0]["weighted_retention"]
    assert expected == pytest.approx(got, abs=1e-6)


def test_test_snapshot_churn_label(sales, results):
    """Recompute the test-snapshot label from scratch: active in the 365 days to 2011-09-01, no order in the next 90."""
    s = sales[sales["Customer ID"].notna()]
    d = s.InvoiceDate.dt.normalize()
    snap = pd.Timestamp("2011-09-01")
    eligible = set(s.loc[(d <= snap) & (d > snap - pd.Timedelta(days=365)), "Customer ID"])
    returned = set(s.loc[(d > snap) & (d <= snap + pd.Timedelta(days=90)), "Customer ID"])
    churn = np.mean([c not in returned for c in eligible])
    m = results["model"]
    assert len(eligible) == m["test_rows"]
    assert churn == pytest.approx(m["test_churn_rate"], abs=1e-9)


def test_model_beats_recency_but_not_rfm(results):
    """The documented headline: a real gain over the recency rule, none that is statistically clear over RFM."""
    m = results["model"]
    assert m["auc_gain_vs_recency_ci95"][0] > 0
    assert m["auc_gain_vs_rfm_ci95"][0] < 0 < m["auc_gain_vs_rfm_ci95"][1]


def test_no_leakage_in_split(results):
    m = results["model"]
    last_train = pd.Timestamp(m["train_snapshots"][-1])
    assert last_train + pd.Timedelta(days=90) < pd.Timestamp(m["test_snapshot"])
