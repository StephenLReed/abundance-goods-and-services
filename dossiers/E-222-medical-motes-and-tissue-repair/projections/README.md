# E-222 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. It uses standard Python and the [shared contract model](../../../portfolio/contract_model.py).

- [Forecast](approved_forecast.csv), [E-037 conditional timing](original_timing.csv), [rare-event bounds](rare_events.csv), [site capacity](site_capacity.csv) and [financing sensitivity](payer_sensitivity.csv) separate biological and logistical evidence and hypothetical assumptions.
- [Market](market.csv), [annual cash](commercial_cash.csv), [2036](commercial_2036.csv) and [year ten](commercial_year_10.csv) replay three separate adjacent offerings from [offer inputs](../offers.csv).
- [Clinical funding](clinical_funded.csv), [scored paid years](paid_years.csv) and [year ten](clinical_year_10.csv) replay six [conditional programme cases](../programme.csv), with condition date equal to the later required date. Budgeted patients and cost do not establish clinical evidence. The [independent scorer](../acceptance.py) uses recorded outcomes. Values use constant 2026 dollars.
