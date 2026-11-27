# Projection replay

Run `python -B model.py` from the dossier with the Python standard library and the portfolio contract model. Inputs are [programme scenarios](../programme.csv) and [commercial offers](../offers.csv). Values are real 2026 dollars.

- [Programme cash](programme_cash.csv), [2036 cut](programme_2036.csv) and [year 10](programme_year_10.csv) show practical coverage, allowances for site deployment, clinician capacity and outlays.
- [Operating cost sensitivity](cost_sensitivity.csv), [staff capacity](capacity_sensitivity.csv) and [household sensitivity](household_sensitivity.csv) show the consequences of different workloads and correlated household access.
- [Commercial accounts and money](commercial_cash.csv), [2036 cut](commercial_2036.csv), [year 10 cut](commercial_year_10.csv) and [TAM](markets.csv) show adjacent offers and cash scenarios.

The annualized network model supports procurement. The [acceptance code](../acceptance.py) uses frozen weighted records, independently certified scope and observed quality and pathway evidence.
