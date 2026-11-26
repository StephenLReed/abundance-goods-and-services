# E-218 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. The model uses standard Python and the [portfolio contract model](../../../portfolio/contract_model.py).

- [Original forecast](approved_forecast.csv), [simplified source contribution](exposure_balance.csv), [owner stock thresholds](reference_species_thresholds.csv), [placements](placement_distribution.csv) and [independent evidence sizing](independent_measurement_sizing.csv) make observed versus modeled quantities distinct.
- [Account markets](commercial_markets.csv), [cash](commercial_cash.csv), [2036 results](commercial_2036.csv), [year ten](commercial_year_10.csv) and [cash inputs](../offers.csv) replay three independent products and six cases.
- [Programme assumptions](../programme.csv), [2035–36 summary](programme_2035_36.csv) and [full clinical, survey and support costs](programme_cash.csv) track actual annual budget requirements under conditional programme and distribution paths. The stock model is a hypothetical application to fixed 2026 species-denominator references. Use independent contemporary measurements to resolve ownership.
- The [scorer](../acceptance.py) applies verified replication and audited survey inputs only. Do not treat hypothetical stock or positive numerics as clinical evidence. All costs and receipts are constant 2026 dollars.
