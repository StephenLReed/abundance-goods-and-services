# E-016 reproducibility

Run `python -B model.py` from the [dossier directory](../README.md). It reads [assumptions](../assumptions.json), uses the repository [paid account model](../../../portfolio/contract_model.py), and writes all CSVs deterministically. The forecast rows transcribe the approved report's AST00 replay. The remaining study rows are synthetic or modeled. Cash uses real 2026 dollars.

| Measure | Output |
|---|---|
| Approved forecasts, physical sensitivity and active reach | [Original forecast](approved_forecast.csv) · [Tenure parameters](tenure_parameters.csv) · [U.S. adoption](household_adoption.csv) · [Series supply ramp](high_installation_backcast.csv) · [Energy and water](system_resource_sensitivities.csv) |
| Event and original field gates | [Water cases](original_water_event_examples.csv) · [Air cases](original_air_event_examples.csv) · [Physical handovers](original_handover_event_examples.csv) · [Cohort cases](original_field_study_examples.csv) · [Original cohort denominators](original_cohort_denominators.csv) · [Count sensitivity](cadence_and_sample_sensitivity.csv) |
| Finance and delivery | [Market terms](market_terms.csv) · [Cash cases](cash_summary.csv) · [Annual cash](annual_cash.csv) · [Factory and site hours](production_and_site_hours.csv) · [Supplier coverage](provider_reach.csv) · [Study expense](original_study_budgets.csv) |
