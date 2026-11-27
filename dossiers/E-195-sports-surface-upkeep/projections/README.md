# Projection replay

Run `python -B model.py` from the dossier. Source inputs are [surface plans](../surfaces.csv) and [adjacent accounts](../offers.csv). All money is real 2026 dollars.

- [Surface cash](surface_cash.csv), [2036 surface-by-surface](surface_2036.csv), [combined cash](combined_cash.csv), [combined 2036](combined_2036.csv), [combined year 10](combined_year_10.csv), and [surface markets](surface_market.csv).
- [Contract cash](commercial_cash.csv), [2036](commercial_2036.csv), [year 10](commercial_year_10.csv), and [offer markets](offer_markets.csv).
- [Original site opportunity precision](site_precision.csv), [hidden labor](labor_sensitivity.csv), [duty windows](duty_windows.csv), and [approved forecast](approved_forecast.csv) are sensitivities or reference probabilities. [Acceptance](../acceptance.py) evaluates original operational records.
