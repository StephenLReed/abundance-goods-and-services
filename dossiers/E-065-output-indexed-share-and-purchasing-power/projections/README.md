# E-065 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier directory.

- [Fiscal month ledger](fiscal_months.csv) and [original gates](rule_scores.csv) show synthetic vintages, payments and 13 cases.
- [Historical proxy](historical_proxy.csv) uses the bundled [BEA](../data/bea_annual.csv) and [BLS](../data/bls_monthly.csv) frozen extracts to replay counterfactual price comparisons.
- [Discretionary baskets](discretionary_baskets.csv) show synthetic fixed initial expenditures and priced availability adjustments.
- [Public annual cash](public_annual.csv) and [public summary](public_summary.csv) provide each path's first ten operating years and an annual planning view through 2045.
- [Vendor annual cash](vendor_annual.csv) and [vendor summary](vendor_summary.csv) provide standalone institution contract economics.

Public and private cash projections use constant 2026 dollars. The settlement replay labels nominal values and 2025-dollar purchasing power separately.
