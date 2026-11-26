# E-220 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. This uses standard Python and the [shared contract model](../../../portfolio/contract_model.py).

- [Approved forecast](original_forecast.csv), [coral stress](reef_response.csv) and [forest recovery rate](forest_rate_reference.csv) reproduce probability, cover-area arithmetic and quantitative gate sensitivities.
- [Markets](markets.csv), [cash flows](commercial_cash.csv), [2036 results](commercial_2036.csv) and [year ten](commercial_year_10.csv) cover three stand-alone commercial products with six cases each. Modify the explicit [offer assumptions](../offers.csv) to retest.
- [Programme assumptions](../programme.csv), [annual spending](funded_work.csv), [2036 financing](funded_2036.csv) and [year ten](funded_year_10.csv) scope seven cost and service cases in constant 2026 dollars. Planned areas or performance thresholds do not establish a pass.
- Apply the [independent scorer](../acceptance.py) to actual retained, matched and authorized observations, independently of cash or site targets.
