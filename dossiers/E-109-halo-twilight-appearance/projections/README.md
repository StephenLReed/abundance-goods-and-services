# Reproduce E-109 models

Run `python -B model.py` from the [dossier directory](../README.md). It reads [offer assumptions](../assumptions.json) and the [shared contract model](../../../portfolio/contract_model.py). Cash is in real 2026 dollars. Scope records are synthetic. The original probability table transcribes the approved scenario replay.

| Measures | Outputs |
|---|---|
| Original geometry and visible outcome | [Approved probabilities](approved_forecast.csv) · [Original night cases](original_night_examples.csv) · [Original seasonal campaign](original_campaign_examples.csv) · [Glint examples](original_glint_examples.csv) · [Orbital and photometric sensitivity](orbital_and_photometry_sizing.csv) |
| Forecast and reach | [Original prospective forecast cases](predeclared_forecast_service_examples.csv) · [Seasonal campaign sensitivity](seasonal_night_capacity_sensitivity.csv) · [Adoption and attendance](annual_us_service_uptake.csv) · [Series service backcast](series_high_service_backcast.csv) · [Provider gaps](lead_providers_and_scope_gap.csv) |
| Financial, field and public operations | [Market terms](market_terms.csv) · [Offer cash summaries](cash_summary.csv) · [Annual projections](annual_cash.csv) · [Site and staff capacity](commissioning_and_support_capacity.csv) · [Public programs](funded_public_monitoring.csv) · [Independent validation costs](independent_qualification_budget.csv) |
