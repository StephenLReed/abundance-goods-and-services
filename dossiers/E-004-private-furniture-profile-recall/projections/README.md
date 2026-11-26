# Reproduce the work

From the E-004 directory run `python -B model.py`. It uses the local model inputs in [assumptions.json](../assumptions.json), Python's standard library, the shared financial functions and committed E-001 and E-003 projections. No field data or external services are needed for reproduction.

| Output | What it shows |
|---|---|
| [Measured coordinate crosswalk](measured_coordinate_crosswalk.csv) and [original profile scopes](original_profile_scope_cases.csv) | Physical tolerance and compatibility, scoping, recovery and unacceptable disclosure |
| [Original cases](original_home_and_portable_examples.csv), [households](original_household_assignment.csv), [by offer](offer_scope_results.csv) and [overall results](joint_field_scopes.csv) | Fixed original fictional trial examples, denominators and independent offer and venue qualification |
| [Original learning examples](original_future_learning_examples.csv) and [held-out gates](heldout_learning_gates.csv) | Original enrolment, retained exits, clustered participant uncertainty and evidence of safety |
| [Offline original scopes](offline_original_scopes.csv), [zero-error sample plan](zero_observed_error_sample_plan.csv) and [time comparison](comparison_ownership_time.csv) | Cold start, scoped consent and revocation, rare error reporting and comparable time |
| [Serial-bound combination](serial_bound_scope_combinations.csv) and [original forecast](source_forecast.csv) | Same-serial proof branches and reproduction of the approved report model |
| [Households](household_adoption.csv), [climate detail](by_climate.csv), [high-case timing](high_by_year.csv), [learning cutoff](learning_cohort_cutoffs.csv) and [venue capacity](nonhome_capacity.csv) | Modeled national adoption, installed supply limits and network capacity |
| [Independent provider balance](verified_other_provider_supply.csv), [optional sponsors](optional_sponsor_program.csv) and [trial resources](independent_study_funding.csv) | Commercial shortfalls, optional direct funding and early independent proof |
| [Market terms](market_terms.csv), [annual cash](annual_cash.csv), [cash summary](cash_summary.csv) and [physical delivery](physical_delivery_and_reserves.csv) | Seven standalone commercial cases with separate setup, capacity, warranty and cost scope |

All measurement cases are synthetic. The scenario sizes and cost estimates depend on the supplied assumptions. See the [evidence chapter](../evidence.md) and [design](../design.md) for conditions under which field evidence can replace them.
