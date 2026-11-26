# E-219 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier. The model uses standard Python and the [shared cash model](../../../portfolio/contract_model.py).

- [Forecast](approved_forecast.csv), [soil geometry](soil_volumes.csv), [watershed load](watershed_balance.csv) and [waste residuals](matched_waste_disposal.csv) provide original replays and transparent case assumptions.
- [Markets](market.csv), [cash flows](commercial_cash.csv), [2036](commercial_2036.csv) and [year ten](commercial_year_10.csv) replay four services with six cases each from the [account schedule](../offers.csv).
- [Managed and conditional programme settings](../programme.csv), [2035–36](paired_performance_years.csv), [annual costs](funded_programmes.csv) and [year ten](funded_year_10.csv) cover six operating paths. Numerical targets require independent observations and approval. The [scorer](../acceptance.py) uses actual documented records.
