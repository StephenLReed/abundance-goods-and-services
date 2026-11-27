# Projection replay

Run `python -B model.py` from this directory. It uses the standard library and existing portfolio account simulator. Assumptions are in [programme.csv](../programme.csv) and [offers.csv](../offers.csv). Values are real 2026 dollars.

- [Programme cash](programme_cash.csv) including [2036](programme_2036.csv) and [year 10](programme_year_10.csv) shows funded service, capacity and residual need.
- [Commercial cash](commercial_cash.csv), [2036](commercial_2036.csv), [year 10](commercial_year_10.csv) and [markets](markets.csv) cover the adjacent contracts.
- [Sampling](sampling_sensitivity.csv) and [staffing](staffing_sensitivity.csv) results are planning approximations. Actual waits and paired reach require observed matched records, independent confidence bounds and the [acceptance checks](../acceptance.py).
