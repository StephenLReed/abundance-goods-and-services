# E-290 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. It uses Python's standard library, the [portfolio contract model](../../../portfolio/contract_model.py) and the [E-216 clinical score interfaces](../../E-216-long-lived-functional-dogs/acceptance.py).

- [Approved forecasts](approved_forecast.csv) preserve the published probabilities.
- [Tail sensitivity](tail_response_sensitivity.csv) and [repeat measurements](repeat_measurement_sensitivity.csv) give illustrative conditional checks using stated observations, without assigning current clinical effect.
- [Market](aggregate_markets.csv), [commercial cash](commercial_cash.csv) and [summary](commercial_summary.csv) cover two separately sold products and six cases from the [editable offer assumptions](../offers.csv).
- [Funded research](funded_research.csv), [2036](budget_in_2036.csv) and [year ten](funded_year_10.csv) represent six operating paths and their [programme settings](../programme.csv). Scheduled projections are separate from actual observations in the [acceptance scorer](../acceptance.py).
