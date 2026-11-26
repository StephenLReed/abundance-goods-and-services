# E-221 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. It uses standard Python and the [shared cash model](../../../portfolio/contract_model.py).

- [Forecast](original_forecast.csv), [leakage](leakage_geometry.csv), [engineering recovery](engineering_recovery.csv), [material volume](material_balance.csv), [sampling](sampling.csv) and [avoided maintenance](avoided_maintenance.csv) separate measurable properties and illustrative assumptions.
- [Commercial markets](commercial_markets.csv), [annual cash](commercial_cash.csv), [2036](commercial_2036.csv) and [year ten](commercial_year_10.csv) replay three stand-alone products, with [editable terms and demand](../offers.csv).
- [Field funding](funded_programme.csv), [2035–36](funded_2035_2036.csv) and [year ten](funded_year_10.csv) replay six conditional cases with [editable field and cost assumptions](../programme.csv). The [acceptance scorer](../acceptance.py) counts only independent observed outcomes. Estimates use constant 2026 dollars.
