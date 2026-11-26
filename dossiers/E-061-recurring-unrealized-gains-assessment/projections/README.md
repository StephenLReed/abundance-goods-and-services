# E-061 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier directory. The model uses the Python standard library and the portfolio's shared paid-account and cash calculator.

- [Assessment cohorts](assessed_tax_cohorts.csv) distinguish original value, coverage, loss, assessed liability, credits, hardship and scheduled amount.
- [Cash postings](fiscal_posting_ledger.csv) groups net cleared cash by modeled posting date, tax year and asset tag. Entries use constant 2026 dollars.
- [Annual public budgets](annual_fiscal.csv) and [fiscal case summary](fiscal_summary.csv) show the 2031–2040 program by legal embodiment and scenario, requested appropriations, spending, actual cash attributed to the original cohorts and comparator results.
- [Original gate fixtures](gates_fixture.csv) test recurring law, scope, posting cutoff, unique original filers, private cash, dedicated payouts and alternative counterfactuals. [Deflator examples](deflator_fixture.csv) demonstrate the posting-year operation with hypothetical indices.
- [Annual vendor accounts and cash](vendor_annual.csv) and [vendor summary](vendor_summary.csv) treat the reconciliation service independently from tax collection.

The original dossier forecast is reported as a source judgment. These cases are scenarios and fixtures for design verification.
