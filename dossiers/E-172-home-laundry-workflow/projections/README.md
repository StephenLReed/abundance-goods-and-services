# Replay

Run `python -B model.py`. Inspect [household operations](adoption_2036.csv), [cash forecasts](sales_cash.csv), [year ten](sales_year_10.csv), [market assumptions](markets.csv), [all-item yield](reliability.csv), [service cycle](work_cycle.csv), [kit affordability](ownership.csv) and the [approved probabilities](approved_forecast.csv). Edit [sector inputs](../horizon.csv) and [offer inputs](../offers.csv) independently.

The engineering model uses explicit per-item compounding, a separately modeled installation-level outage and standard plant times as illustrations. The model case rates and active times summarize hypothetical proof cohorts. Every original load, time and item still needs independent field measurement and scoring. The kit calculation excludes the capital attributable to household washer and dryer and states useful life assumptions.
