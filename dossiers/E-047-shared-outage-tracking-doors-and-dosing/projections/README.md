# E-047 quantitative replay

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier directory with Python 3.10 or later. Inputs are [assumptions](../assumptions.json), the [EIA historical extract](../eia_series.csv), and the repository's [shared cohort helper](../../../portfolio/contract_model.py). The incident and matched outcomes are synthetic, and pricing and adoption are planning cases.

| Output | Scope |
|---|---|
| [Selection candidates](event_selection_options.csv), [verdicts](incident_verdicts.csv), [original opportunity examples](original_opportunity_examples.csv), [window outcomes](window_outcomes.csv) | Independent regional selection before outcomes, original cases, same cause, fallback bounds and exact endpoint decisions |
| [Source probabilities](original_forecast.csv), [shared cause sensitivity](correlation_sensitivity.csv), [EIA holdout](eia_trend_replay.csv) | Original judgment, dependence-preserving examples and out-of-sample validation on the imperfect proxy |
| [Matched protections](matched_local_protections.csv), [restoration](safe_restoration.csv) | Using the same simulated opportunity counts, independently qualified protective observations and future authorized action after reconciliation |
| [High regional requirements](high_regional_readiness.csv), [annual public plan](funded_public_operating_years.csv), [2036 public summary](funded_program_2036.csv) | Observation regions, qualified historical cohorts, funded case capacity, staffing and ten-year public cash |
| [Markets](market_assumptions.csv), [operator summary](cash_summary.csv), [annual paid cases](annual_paid_cash.csv), [delivery capacity](qualified_capacity.csv), [staff fee sensitivity](staffed_fee_sensitivity.csv) | Six businesses under five ten-year cases with paid standby, hardware replacements, staffing, geographic adoption and robotics sensitivity |

Each background assumption can be changed and replayed. Opportunity records deliberately contain no real identity, site, drug amount, operational disturbance instructions or geographic detail. Readiness outputs and synthetic incident adjudication use separate scope. Operator projections use real 2026 dollars.
