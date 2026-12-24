# 09 · Assumptions and limitations

- **Churn is inferred.** There are no contracts; "churn" means 90 days without an order. Some "churned" customers
  return later. The 90-day window follows the data (81% of repeat orders arrive within 90 days) but is a choice.
- **Seasonality.** One test snapshot (1 Sep 2011) falls in peak season, so calibration is off and the result may
  differ at other times of year. A rolling evaluation across more snapshots would be stronger; the data (two years)
  limits this.
- **Old data.** 2009–2011; online buying behaviour has changed since. The methods transfer, the numbers may not.
- **One retailer, mostly UK** (84% of known-customer revenue). Country effects are hard to study: many countries
  have few customers.
- **Guest checkouts** (13% of revenue) are excluded from customer metrics.
- **Customer = Customer ID.** A business with several IDs, or a shared ID, is counted as given.
- **Revenue at risk** is an estimate built on model probabilities and recent spend, not an observed loss.
- **Early-repeat value (finding 3)** is correlational and partly mechanical.
- **Model scope.** Behavioural features only; no product, price, service or marketing-contact data.
- **Cost and margin are not in the data**, so customer value is revenue, not profit.
