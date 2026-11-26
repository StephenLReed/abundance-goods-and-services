# E-147 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the directory. It uses standard Python and the [shared annual account model](../../../portfolio/contract_model.py).

- [Approved forecast](original_forecast.csv), [volumetric envelopes](largest_envelope.csv), [energy and work time](energy_and_work_time.csv) and [original work orders](original_job_sensitivity.csv) preserve explicit original gates and modeling assumptions.
- [Market](market.csv), [yearly cash](commercial_cash.csv), [2036](commercial_2036.csv) and [ten operating years](commercial_year_10.csv) cover four separate products in six commercial cases from [offer assumptions](../offers.csv).
- [Funded work](funded_work.csv), [2036](funded_2036.csv) and [year ten](funded_year_10.csv) cover six readiness cases from [operating inputs](../programme.csv). The [scorer](../acceptance.py) applies actual evidence independently. All costs and receipts use constant 2026 dollars.
