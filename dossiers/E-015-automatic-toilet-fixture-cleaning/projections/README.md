# Reproduce E-015 projections

Run `python -B model.py` from the [dossier directory](../README.md). Python uses the standard library and the checked-in [E-014 model](../../E-014-prestand-automated-toilet-hygiene/adoption.py). The model writes the linked CSV files deterministically. Inputs use real 2026 dollars where applicable. Study rows are synthetic checks of acceptance logic.

| Question | Outputs |
|---|---|
| Approved forecast and household deployment | [Source replay](approved_forecast.csv), [household estimates](home_adoption.csv), [tenure inputs](original_tenure_case_rates.csv), [series supply ramp](high_household_backcast.csv), [national active gate](national_active_one_percent_examples.csv) |
| Verify the original departure and the study | [Individual scope cases](single_original_departure_scope.csv), [departure-level events](original_departure_examples.csv), [per-home original samples](original_home_denominators.csv), [independent paired comparison](blinded_paired_examples.csv), [study gates](household_service_gates.csv), [labor comparisons](routine_labor_original_comparison.csv), [surface joint sensitivity](surface_joint_risk.csv) |
| Public operation, budget and resource demand | [Original operator site scope](original_public_site_scope.csv), [public estimates](public_service_adoption.csv), [funded cases](funded_public_program_over_time.csv), [water and public capacity](water_and_public_capacity.csv) |
| Commercial projections and actual capacity | [TAM and offer unit economics](market_terms.csv), [cash summary](cash_summary.csv), [annual cash](annual_cash.csv), [actual qualified production and visits](qualified_production_and_installation.csv), [provider coverage and gaps](qualified_coverage_and_gaps.csv), [independent study budget](independent_study_budget.csv) |
