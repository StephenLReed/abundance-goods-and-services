# E-261 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. The replay uses Python and the [shared contract model](../../../portfolio/contract_model.py).

- [Approved forecast](approved_forecast.csv), [trial accrual](study_and_center_accrual.csv), [responder sample sizing](responder_design.csv), [historical-fit sensitivity](historical_fit_sensitivity.csv) and [candidate dependence](candidate_dependence.csv) preserve separate evidence and planning assumptions.
- [Markets](markets.csv), [commercial annual cash](commercial_cash.csv), [2036](commercial_2036.csv) and [year ten](commercial_year_10.csv) use the [adjacent offer inputs](../offers.csv).
- [Programme inputs](../programme.csv), [funded programme](funded_programme.csv), [access by cutoff](access_by_cutoff.csv) and [year ten](funded_year_10.csv) separate trials, actually scheduled access, payment and other support. Actual clinically verified fields are required by the [acceptance scorer](../acceptance.py). Financial estimates use constant 2026 dollars.
