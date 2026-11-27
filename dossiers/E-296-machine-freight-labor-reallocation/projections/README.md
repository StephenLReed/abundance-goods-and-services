# Replay models

Run `python -B model.py` from this directory. Values are real 2026 dollars.

- [Fleet cash](freight_cash.csv), [2036](freight_2036.csv), [operating year 10](freight_year_10.csv) and [freight TAM](fleet_tam.csv) use the explicit [fleet inputs](../fleet.csv).
- [Contract cash](commercial_cash.csv), [2036](commercial_2036.csv), [year 10](commercial_year_10.csv) and [contract TAM](markets.csv) use the [offer inputs](../offers.csv).
- [Crash precision](crash_precision.csv), [hours](loaded_hour_sensitivity.csv), [workers](worker_sensitivity.csv) and the [approved forecast](approved_forecast.csv) separate planning sensitivity from claimed outcomes. The [acceptance checker](../acceptance.py) uses independent original records and review evidence.
