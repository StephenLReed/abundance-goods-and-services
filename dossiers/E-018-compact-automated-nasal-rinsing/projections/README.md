# Reproduce E-018 model outputs

Run `python -B model.py` in the [dossier directory](../README.md). It uses the checked-in [contract model](../../../portfolio/contract_model.py) and [offer inputs](../assumptions.json). Acceptance records are synthetic. The original scenario CSV transcribes approved CNR00 probabilities. Financial projections are in real 2026 dollars.

| Measure | Output |
|---|---|
| Forecast and deployment | [Source milestones](approved_forecast.csv) · [U.S. reach](household_adoption.csv) · [Eligibility inputs](eligible_household_inputs.csv) · [Supplier coverage](lead_scope_coverage.csv) · [High supply backcast](high_supply_backcast.csv) |
| Evidence and scope | [Package](synthetic_package_scope.csv) · [Bench](synthetic_bench_scope.csv) · [Events](synthetic_cycles_scope.csv) · [Paid original cohort](original_paid_study_examples.csv) · [Weighted active household examples](weighted_population_examples.csv) · [Fixture and time burden](fixture_and_personal_burden.csv) · [Evidence budgets](study_budget.csv) |
| Business plan | [TAM and price](market_terms.csv) · [Ten-year summaries](offer_summary.csv) · [Annual cash](annual_cash.csv) · [Actual supply and support](qualified_capacity.csv) · [Funded procurement](access_procurement.csv) |
