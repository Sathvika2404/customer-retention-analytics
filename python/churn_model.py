"""Predict 90-day customer inactivity ("churn") with leakage-safe, time-based validation.

Definition (non-contractual business, so churn is inferred from behaviour):
  At a snapshot date S, a customer is *eligible* if they ordered at least once in the 365 days up to S.
  The customer is labelled CHURNED if they place no order in the 90 days after S (S, S + 90].
  90 days is chosen from the data: 81% of repeat orders arrive within 90 days of the previous one (a03).

Leakage controls
  * Every feature uses only orders dated <= S. Labels use only orders dated > S.
  * Time-based split: models train on snapshots whose 90-day label window ends before the test snapshot
    starts, so no future information reaches training.
      train snapshots: 2010-12-01 ... 2011-06-01 (monthly, 7 snapshots; label windows end by 2011-08-30)
      test snapshot:   2011-09-01 (label window to 2011-11-30; data runs to 2011-12-09)
  * Hyperparameters are chosen on the last training snapshot (2011-06-01) with models fit on the earlier six.
  * The same customer appears in several training snapshots; the test snapshot is later in time, which is what
    a deployed model would face.

Models compared on the untouched test snapshot
  B1 recency rule      score = days since last order (the obvious baseline a manager would use)
  B2 RFM score         score = -(R + F + M) quintile score
  M1 logistic regression on standardised, log-transformed features
  M2 histogram gradient boosting

Outputs: outputs/model/*.csv|json, and the scored customer table used by Power BI.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "model"
HORIZON = 90
LOOKBACK = 365
TRAIN_SNAPSHOTS = pd.date_range("2010-12-01", "2011-06-01", freq="MS")
TEST_SNAPSHOT = pd.Timestamp("2011-09-01")
SCORE_SNAPSHOT = pd.Timestamp("2011-12-09")  # end of data: scores are predictions, labels unknown
SEED = 42

FEATURES = ["recency_days", "orders_365", "revenue_365", "orders_90", "revenue_90", "tenure_days",
            "avg_order_value", "distinct_products_365", "avg_gap_days", "order_trend", "cancel_rate_365",
            "is_uk"]
LOG_FEATURES = ["recency_days", "orders_365", "revenue_365", "orders_90", "revenue_90", "tenure_days",
                "avg_order_value", "distinct_products_365", "avg_gap_days"]


def load(con) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    orders = con.execute("SELECT customer_id, invoice, order_date, order_value, distinct_products "
                         "FROM customer_orders").df()
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    canc = con.execute("SELECT customer_id, invoice_date, cancelled_amount FROM fact_cancellations "
                       "WHERE customer_id IS NOT NULL").df()
    canc["invoice_date"] = pd.to_datetime(canc["invoice_date"])
    cust = con.execute("SELECT customer_id, is_uk FROM dim_customer").df()
    return orders, canc, cust


def features_at(s: pd.Timestamp, orders, canc, cust) -> pd.DataFrame:
    """Features from orders on or before snapshot s (no information after s)."""
    past = orders[orders.order_date <= s]
    first = past.groupby("customer_id").order_date.min()
    w = past[past.order_date > s - pd.Timedelta(days=LOOKBACK)]
    g = w.groupby("customer_id")
    f = pd.DataFrame({
        "recency_days": (s - g.order_date.max()).dt.days,
        "orders_365": g.invoice.nunique(),
        "revenue_365": g.order_value.sum(),
        "distinct_products_365": g.distinct_products.sum(),
    })
    w90 = w[w.order_date > s - pd.Timedelta(days=90)].groupby("customer_id")
    f["orders_90"] = w90.invoice.nunique().reindex(f.index).fillna(0)
    f["revenue_90"] = w90.order_value.sum().reindex(f.index).fillna(0)
    prev90 = w[(w.order_date <= s - pd.Timedelta(days=90)) & (w.order_date > s - pd.Timedelta(days=180))]
    f["order_trend"] = f["orders_90"] - prev90.groupby("customer_id").invoice.nunique().reindex(f.index).fillna(0)
    f["tenure_days"] = (s - first.reindex(f.index)).dt.days
    c = canc[(canc.invoice_date <= s) & (canc.invoice_date > s - pd.Timedelta(days=LOOKBACK))]
    cancelled = c.groupby("customer_id").cancelled_amount.sum().reindex(f.index).fillna(0)
    f["cancel_rate_365"] = (cancelled / f["revenue_365"]).clip(0, 1)
    f["revenue_365"] = (f["revenue_365"] - cancelled).clip(lower=0)  # net of cancellations
    f["avg_order_value"] = f["revenue_365"] / f["orders_365"]
    days = w.sort_values("order_date").groupby("customer_id").order_date
    span = (days.max() - days.min()).dt.days
    f["avg_gap_days"] = (span / (f["orders_365"] - 1)).where(f["orders_365"] > 1, np.nan)
    f["avg_gap_days"] = f["avg_gap_days"].fillna(LOOKBACK)  # single-order customers: no observed gap
    f = f.join(cust.set_index("customer_id")["is_uk"].astype(int))
    f["snapshot"] = s
    return f.reset_index()


def label_at(s: pd.Timestamp, f: pd.DataFrame, orders) -> pd.Series:
    fut = orders[(orders.order_date > s) & (orders.order_date <= s + pd.Timedelta(days=HORIZON))]
    returned = set(fut.customer_id)
    return (~f.customer_id.isin(returned)).astype(int)


def build_set(snapshots, orders, canc, cust) -> pd.DataFrame:
    parts = []
    for s in snapshots:
        f = features_at(s, orders, canc, cust)
        f["churned"] = label_at(s, f, orders)
        parts.append(f)
    return pd.concat(parts, ignore_index=True)


def rfm_score(df: pd.DataFrame) -> pd.Series:
    """Quintile RFM score computed within each snapshot (higher = better customer)."""
    def q(x, asc=True):
        r = x.rank(method="first", ascending=asc)
        return np.ceil(r / len(x) * 5)
    out = []
    for _, g in df.groupby("snapshot"):
        out.append(q(-g.recency_days) + q(g.orders_365) + q(g.revenue_365))
    return pd.concat(out).reindex(df.index)


def logit_model(c=1.0):
    log_idx = [FEATURES.index(n) for n in LOG_FEATURES]

    def tx(X):
        X = np.array(X, dtype=float).copy()
        X[:, log_idx] = np.log1p(np.clip(X[:, log_idx], 0, None))
        return X
    return make_pipeline(FunctionTransformer(tx), StandardScaler(),
                         LogisticRegression(C=c, max_iter=2000))


def gbm_model(lr=0.05, leaves=15, min_leaf=50):
    return HistGradientBoostingClassifier(learning_rate=lr, max_leaf_nodes=leaves, min_samples_leaf=min_leaf,
                                          max_iter=300, l2_regularization=1.0, random_state=SEED)


def lift_at(y, p, frac):
    n = max(1, int(round(len(y) * frac)))
    idx = np.argsort(-p)[:n]
    return float(np.mean(y[idx]) / np.mean(y)), float(np.sum(y[idx]) / np.sum(y))


def metrics(y, p, prob=True):
    out = {"roc_auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p)}
    lift, recall = lift_at(y, p, 0.2)
    out["lift_top20"] = lift
    out["recall_top20"] = recall
    out["precision_top20"] = recall * y.sum() / max(1, int(round(len(y) * 0.2)))
    if prob:
        out["brier"] = brier_score_loss(y, p)
        out["log_loss"] = log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))
    return out


def bootstrap_auc_diff(y, p1, p2, n=1000):
    rng = np.random.default_rng(SEED)
    diffs, a1s = [], []
    idx_all = np.arange(len(y))
    for _ in range(n):
        idx = rng.choice(idx_all, size=len(y), replace=True)
        if y[idx].min() == y[idx].max():
            continue
        a1 = roc_auc_score(y[idx], p1[idx])
        diffs.append(a1 - roc_auc_score(y[idx], p2[idx]))
        a1s.append(a1)
    return (float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5)),
            float(np.percentile(a1s, 2.5)), float(np.percentile(a1s, 97.5)))


def run(con) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    orders, canc, cust = load(con)
    train = build_set(TRAIN_SNAPSHOTS, orders, canc, cust)
    test = build_set([TEST_SNAPSHOT], orders, canc, cust)

    # ---- hyperparameter choice: fit on the first six snapshots, evaluate on 2011-06-01
    fit_part = train[train.snapshot < TRAIN_SNAPSHOTS[-1]]
    val_part = train[train.snapshot == TRAIN_SNAPSHOTS[-1]]
    Xf, yf, Xv, yv = fit_part[FEATURES], fit_part.churned, val_part[FEATURES], val_part.churned
    tuning = []
    for c in (0.01, 0.1, 1.0, 10.0):
        m = logit_model(c).fit(Xf, yf)
        tuning.append({"model": "logistic", "params": f"C={c}", "val_roc_auc": roc_auc_score(yv, m.predict_proba(Xv)[:, 1])})
    for lr in (0.03, 0.1):
        for leaves in (7, 15, 31):
            m = gbm_model(lr, leaves).fit(Xf, yf)
            tuning.append({"model": "gbm", "params": f"lr={lr},leaves={leaves}",
                           "val_roc_auc": roc_auc_score(yv, m.predict_proba(Xv)[:, 1])})
    tuning = pd.DataFrame(tuning)
    best_c = float(tuning[tuning.model == "logistic"].sort_values("val_roc_auc").iloc[-1].params.split("=")[1])
    gp = tuning[tuning.model == "gbm"].sort_values("val_roc_auc").iloc[-1].params
    best_lr, best_leaves = float(gp.split(",")[0].split("=")[1]), int(gp.split(",")[1].split("=")[1])

    # ---- final fit on all training snapshots, single evaluation on the test snapshot
    X, y = train[FEATURES], train.churned
    Xt, yt = test[FEATURES], test.churned.to_numpy()
    m1 = logit_model(best_c).fit(X, y)
    m2 = gbm_model(best_lr, best_leaves).fit(X, y)
    p1, p2 = m1.predict_proba(Xt)[:, 1], m2.predict_proba(Xt)[:, 1]
    b1 = test.recency_days.to_numpy().astype(float)
    b2 = -rfm_score(test).to_numpy()

    rows = [{"model": "B1 Recency rule (days since last order)", **metrics(yt, b1, prob=False)},
            {"model": "B2 RFM score", **metrics(yt, b2, prob=False)},
            {"model": f"M1 Logistic regression (C={best_c:g})", **metrics(yt, p1)},
            {"model": f"M2 Gradient boosting (lr={best_lr:g}, leaves={best_leaves})", **metrics(yt, p2)}]
    perf = pd.DataFrame(rows)
    # Recency rule as a yes/no decision: threshold tuned on training data (Youden's J), applied to test
    thr_grid = np.arange(10, 300, 5)
    tr_y = train.churned.to_numpy()
    youden = [((train.recency_days > t) & (tr_y == 1)).sum() / tr_y.sum()
              - ((train.recency_days > t) & (tr_y == 0)).sum() / (tr_y == 0).sum() for t in thr_grid]
    thr = int(thr_grid[int(np.argmax(youden))])
    pred_rule = (test.recency_days > thr).astype(int).to_numpy()
    rule = {"threshold_days": thr, "accuracy": float((pred_rule == yt).mean()),
            "precision": float(yt[pred_rule == 1].mean()), "recall": float(pred_rule[yt == 1].mean())}

    best_name = "M1" if roc_auc_score(yt, p1) >= roc_auc_score(yt, p2) else "M2"
    pbest = p1 if best_name == "M1" else p2
    lo, hi, alo, ahi = bootstrap_auc_diff(yt, pbest, b1)
    rlo, rhi, _, _ = bootstrap_auc_diff(yt, pbest, b2)

    # Calibration by decile (best model)
    cal = pd.DataFrame({"p": pbest, "y": yt})
    cal["decile"] = pd.qcut(cal.p.rank(method="first"), 10, labels=range(1, 11)).astype(int)
    cal = cal.groupby("decile").agg(customers=("y", "size"), mean_predicted=("p", "mean"),
                                    observed_churn=("y", "mean")).reset_index()

    # Interpretability
    coefs = pd.DataFrame({"feature": FEATURES, "std_coefficient": m1[-1].coef_[0]}).sort_values(
        "std_coefficient", key=np.abs, ascending=False)
    pi = permutation_importance(m2, Xt, yt, scoring="roc_auc", n_repeats=10, random_state=SEED)
    perm = pd.DataFrame({"feature": FEATURES, "auc_drop_mean": pi.importances_mean,
                         "auc_drop_std": pi.importances_std}).sort_values("auc_drop_mean", ascending=False)

    # Statistics: churn rate by order frequency band on the test snapshot, chi-square test of independence
    band = pd.cut(test.orders_365, [0, 1, 2, 4, 9, np.inf], labels=["1", "2", "3-4", "5-9", "10+"])
    ct = pd.crosstab(band, test.churned)
    chi2, pval, dof, _ = stats.chi2_contingency(ct)
    by_band = test.groupby(band, observed=True).churned.agg(customers="size", churn_rate="mean").reset_index()
    by_band.columns = ["orders_365_band", "customers", "churn_rate"]
    by_band["band_order"] = range(1, len(by_band) + 1)
    # 95% Wilson intervals
    z = 1.96
    n, ph = by_band.customers, by_band.churn_rate
    centre = (ph + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    by_band["ci_low"], by_band["ci_high"] = centre - half, centre + half

    # ---- score customers at the end of the data with the chosen model refit on all labelled snapshots
    full = pd.concat([train, test], ignore_index=True)
    final = (logit_model(best_c) if best_name == "M1" else gbm_model(best_lr, best_leaves)).fit(full[FEATURES], full.churned)
    now = features_at(SCORE_SNAPSHOT, orders, canc, cust)
    now["churn_probability"] = final.predict_proba(now[FEATURES])[:, 1]
    now["risk_band"] = pd.cut(now.churn_probability, [0, 0.3, 0.6, 1.0],
                              labels=["Low (<30%)", "Medium (30-60%)", "High (>60%)"], include_lowest=True).astype(str)
    # Revenue at risk: an ESTIMATE = churn probability x the customer's average 90-day revenue over the last year
    now["revenue_at_risk_estimate"] = now.churn_probability * now.revenue_365 * (HORIZON / LOOKBACK)
    scored = now[["customer_id", "churn_probability", "risk_band", "revenue_at_risk_estimate", "recency_days",
                  "orders_365", "revenue_365"]]

    # ---- save
    perf.to_csv(OUT / "model_performance.csv", index=False)
    tuning.to_csv(OUT / "tuning_validation.csv", index=False)
    cal.to_csv(OUT / "calibration_deciles.csv", index=False)
    coefs.to_csv(OUT / "logistic_coefficients.csv", index=False)
    perm.to_csv(OUT / "gbm_permutation_importance.csv", index=False)
    by_band.to_csv(OUT / "churn_by_frequency_band.csv", index=False)
    scored.to_csv(OUT / "scored_customers_2011-12-09.csv", index=False)
    summary = {
        "definition": f"No order in the {HORIZON} days after the snapshot; eligible = ordered in the {LOOKBACK} days before",
        "train_snapshots": [d.date().isoformat() for d in TRAIN_SNAPSHOTS],
        "test_snapshot": TEST_SNAPSHOT.date().isoformat(),
        "train_rows": int(len(train)), "train_churn_rate": float(train.churned.mean()),
        "test_rows": int(len(test)), "test_churn_rate": float(test.churned.mean()),
        "selected_model": best_name,
        "selected_params": {"C": best_c} if best_name == "M1" else {"learning_rate": best_lr, "max_leaf_nodes": best_leaves},
        "auc_gain_vs_recency_ci95": [lo, hi], "auc_gain_vs_rfm_ci95": [rlo, rhi], "selected_auc_ci95": [alo, ahi],
        "calibration_note": "Predicted churn runs above observed on the test window (Sep-Nov, peak season); "
                            "use scores to rank customers, not as exact probabilities.",
        "recency_rule": rule,
        "chi2_orders_band": {"chi2": float(chi2), "dof": int(dof), "p_value": float(pval)},
        "scored_customers": int(len(scored)),
        "scored_high_risk": int((scored.risk_band == "High (>60%)").sum()),
        "revenue_at_risk_estimate_total": float(scored.revenue_at_risk_estimate.sum()),
        "performance": perf.to_dict(orient="records"),
    }
    (OUT / "model_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    con.register("scored_df", scored)
    con.execute("CREATE OR REPLACE TABLE churn_scores AS SELECT * FROM scored_df")
    for name, df in {"model_performance": perf, "churn_by_frequency_band": by_band.assign(
            orders_365_band=by_band.orders_365_band.astype(str)),
            "calibration_deciles": cal}.items():
        con.register(f"{name}_df", df)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM {name}_df")
    return summary


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT / "python"))
    from run_pipeline import build
    c = build()
    print(json.dumps(run(c), indent=2)[:3000])
