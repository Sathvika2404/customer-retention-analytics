# 02 · Technical decisions and why

| Decision | Alternatives | Why this one |
|---|---|---|
| Churn = no order in 90 days | 30 / 60 / 180 days; "never returns" | 81% of repeat orders arrive within 90 days; 30 days would flag half of normal customers; "never" can't be observed near the end of the data |
| Eligible = ordered in prior 365 days | All customers ever | Customers gone for years aren't "at risk", they're gone; including them inflates accuracy |
| Snapshots, monthly | One snapshot | More training examples and different seasons; mirrors how the model would run each month |
| Time-based split | Random split | A random split lets the model learn from the future (the same customer's later behaviour) |
| Logistic regression | Gradient boosting only | Interpretable, calibratable, and here it generalised better; boosting overfit |
| Baselines (recency, RFM) | None | The question is whether ML adds value, not whether it works at all |
| Bootstrap CI on AUC difference | Compare two AUC numbers | 0.769 vs 0.766 looks like a win; the CI shows it isn't distinguishable |
| Net revenue for customer value | Gross | Two customers had £245K of orders cancelled; gross would make them top customers |
| Upper-case stock codes | Leave as is | Same product, two codes; Power BI's case-insensitive keys exposed it |
| Explicit prior-year window in DAX | SAMEPERIODLASTYEAR | Data ends 9 Dec 2011; the built-in compared partial 2011 with full 2010 |
| `DISTINCTCOUNTNOBLANK` for customers | DISTINCTCOUNT | Guest lines have blank IDs; DISTINCTCOUNT would count "blank" as one customer |
| Disconnected tables for model outputs | Relate to customers | They're at a different grain (model, decile, band) |
| Rank-based use of scores | Treat as probabilities | Calibration is off in peak season; ranking is stable |
