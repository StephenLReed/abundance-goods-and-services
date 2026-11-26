# E-262 numerical replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier directory. The standard-library script uses the [shared account cash model](../../../portfolio/contract_model.py).

- [Approved forecast](forecast.csv) preserves the independent technical report's scenarios and ordered comparison.
- [Environment](environment.csv) sweeps dog and human counts, body mass and time using published ground references. [Exposure confidence](exposure_confidence.csv) and [scheduling](schedule_sensitivity.csv) give independent-binomial and common-outage illustrations. They are not outcome or safety validation.
- [Host programme](host_programme.csv), [2036 scope](host_2036.csv) and [year ten](host_end_state.csv) use [scenario assumptions](../scenarios.csv) to size seven delivery paths from preparation in 2027 through ten service years. [Host ceiling](host_ceiling.csv) measures modeled eligible departures, not people or customers.
- [Standalone adjacent markets](commercial_markets.csv), [cash flows](commercial_cash.csv) and [central-horizon cases](commercial_summary.csv) use editable [offer assumptions](../offers.csv) across 2027–2036. Portfolio costs should deduplicate integrated work.
- [Acceptance replay](../acceptance.py) applies the actual eligibility, evidence and recurrence criteria independently of planned targets. Programme budgets use constant 2026 dollars and include neither launch purchase nor guaranteed funding.
