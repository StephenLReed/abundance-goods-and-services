# E-167 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. It uses standard Python and the [shared contract model](../../../portfolio/contract_model.py).

- [Approved outcomes](approved_forecast.csv) replay the original probabilities.
- [Traction](traction.csv), [first-job reliability](first_job_reliability.csv) and [referral load](referral_load.csv) give comparative physical and workload scales. They do not establish clinical or operating safety.
- [B2C market](commercial_markets.csv), [annual flows](commercial_cash.csv), [2036 summary](commercial_2036.csv) and [year ten](commercial_year_10.csv) model five offers independently across six commercial scenarios. Use the [editable offer schedules](../offers.csv) for geography, first service, per-unit economics and capacity.
- [Adoption](coordinated_adoption.csv) is a population and E-133 sensitivity, with overlap assumptions independent of product-level cohorts.
- [Programme](programmed_qualification.csv) and [2036 budgets](qualification_2036.csv) cost six delivery paths specified in the [programme assumptions](../programme.csv).
- Use the independent [acceptance program](../acceptance.py) for actual original orders and veterinarian reference. Planned coverage and scheduled success targets are not observed outcomes. Values are in constant 2026 dollars.
