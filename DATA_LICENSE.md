# Data license and attribution

**Dataset:** Online Retail II
**Creator:** Daqing Chen
**Publisher:** UCI Machine Learning Repository, https://archive.ics.uci.edu/dataset/502/online+retail+ii
**DOI:** 10.24432/C5CG6D
**License:** Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/

> Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D

**What it is:** real transactions of a UK-based, registered, non-store online retailer of gift-ware, many of whose
customers are wholesalers, from 1 December 2009 to 9 December 2011. Customer IDs are anonymous numbers; the data
contains no names, emails or addresses.

**What this repository redistributes (allowed under CC BY 4.0, with attribution):**
- `data/processed/*.parquet`: cleaned and modelled tables derived from the dataset, plus model scores.
- `outputs/`: aggregated analysis results.

**What it does not commit:** the original download (`data/raw/`), which `etl/download_data.py` fetches from UCI and
checks with SHA-256 (`data/raw/MANIFEST.json` records the checksums of the copy used here, downloaded 2026-12-24 UTC).

**Changes made:** sheets stacked and their overlap removed, exact duplicates removed, stock codes upper-cased,
cancellations and non-product lines separated, tables aggregated (see `docs/04_cleaning_transformation.md`).
