# Reproduce E-017 projections

Run `python -B model.py` from the [dossier directory](../README.md). It reads [assumptions](../assumptions.json) and the [shared account model](../../../portfolio/contract_model.py). All cash is real 2026 dollars. Acceptance outputs are synthetic. The source replay transcribes the approved SWM00 scenario outcomes.

| Purpose | Outputs |
|---|---|
| Forecast, adoption and manufacturing | [Approved probabilities](approved_forecast.csv) · [Fit and use assumptions](fit_and_use_inputs.csv) · [Active household scope](active_home_adoption.csv) · [Series high supply and fits](series_high_production_and_fits.csv) · [Supplier coverage](qualified_provider_coverage.csv) |
| Clinically and physically verified scope | [Physical scenarios](synthetic_physical_cases.csv) · [Clinical scenarios](synthetic_clinical_cases.csv) · [Paid original field scenarios](original_paid_study_cases.csv) · [Clinical sample sensitivity](clinical_sample_sensitivity.csv) · [Ordinary use burden](operating_burden.csv) · [Original study budget](independent_validation_budget.csv) |
| Paid and funded delivery | [Market terms](market_terms.csv) · [Offer summary](cash_summary.csv) · [Annual cash](annual_cash.csv) · [Commissioned capacity](qualified_capacity.csv) · [Funded access](contracted_access_program.csv) |
