# 10 · Testing and validation

| Layer | What | Result |
|---|---|---|
| SQL | `sql/04_validation.sql`: 17 blocking checks (row reconciliation, keys, totals, retention logic) + 8 documented data characteristics | 17 / 17 pass, 8 warnings |
| Python (independent) | `tests/test_pipeline.py`: re-reads the raw CSV with pandas, recomputes counts, revenue, customers, reorder gaps, month-1 retention, the test-set churn label; checks no leakage in the split and the documented model headline | 9 / 9 pass |
| Model | Time-based split; tuning on a separate validation snapshot; single evaluation on the test snapshot; 1,000-sample bootstrap CIs for AUC differences; calibration by decile; permutation importance | `outputs/model/` |
| Power BI | 30 DAX queries run against the live model in Power BI Desktop 2.161 and compared with SQL/Python | 30 / 30 pass (`powerbi/KPI_RECONCILIATION_CHECKLIST.md`) |
| Visual | Every report page inspected in Power BI Desktop; screenshots in `powerbi/screenshots/` | Done |

## Defects the checks caught (and fixes)
1. **Mixed-case product codes** (172): Power BI rejected the product key as duplicate during refresh. Fixed in
   staging; added a warning check and a test.
2. **`Segment Customers` ignored the segment on each row** (reconciliation C20: 4,261 instead of 645). The measure
   used a plain `CALCULATE` filter on the same column, which replaces the visual's filter. Fixed with `KEEPFILTERS`.
3. **Year-over-year compared a partial year with a full year** (C04: +1.0% instead of +5.2%). In testing,
   `SAMEPERIODLASTYEAR` returned all of 2010 for the partial 2011. Replaced with an explicit date window capped at the
   last date with sales.
4. **Gross revenue overstated two customers' value** (orders of £168K and £77K cancelled in full): switched customer
   value, RFM and model features to net revenue.

## Leakage controls
- Features use only orders on or before the snapshot; labels only the 90 days after.
- The last training label window ends on 30 Aug 2011, before the test snapshot (1 Sep 2011); a test asserts this.
- Hyperparameters chosen on the last training snapshot with models fit on earlier ones; the test snapshot was
  scored once.

## Reproduce
```powershell
python etl/download_data.py
python python/run_pipeline.py
pytest -q
python python/make_reconciliation_checklist.py
# open powerbi/RetentionChurn/RetentionChurn.pbip, Refresh, then:
powershell -ExecutionPolicy Bypass -File powerbi\reconciliation\run_checks.ps1
python python/make_reconciliation_checklist.py
```
