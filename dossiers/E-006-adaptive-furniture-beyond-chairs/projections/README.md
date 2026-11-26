# Reproduce the dossier

Run `python -B model.py` from the E-006 directory. It reads [assumptions](../assumptions.json), shared finance code and the committed E-004 household denominator and portability scope. It pins original report milestone inputs from E-274 and E-275. No external services or real private data are used in the replay.

| Result | Role |
|---|---|
| [Approved forecast](source_forecast.csv) | Original milestone probabilities, joint dependence bounds and the ordered alternative |
| [Paired physics](paired_physics.csv), [power](paired_power.csv) and [paid gates](independent_original_scope_cases.csv) | Separately scored synthetic heat-transfer confidence, independence, source and original paid activity checks |
| [Household classes](domestic_household_combinations.csv), [adoption](domestic_adoption.csv) and [timing](domestic_high_backcast.csv) | Home selection and physical supply needs without double counting |
| [Road cohorts](road_fleet_cohorts.csv), [bench and transport](bench_and_transport_adoption.csv) and [orbital capacity](orbital_external_capacity.csv) | Actual service denominators, accumulation and external cabin and operator dependencies |
| [National supply gaps](national_high_provider_gaps.csv), [qualified provider coverage](qualified_provider_coverage_by_case.csv), [bench funding sensitivities](bench_public_or_facility_funding.csv), [ten-year funded bench budget](bench_public_annual_budget.csv) and [study costs](independent_acceptance_budget.csv) | Qualified capacities, operator planning and independent acceptance |
| [Market estimates](market_terms.csv), [annual finances](annual_cash.csv), [financial summary](cash_summary.csv) and [physical production](production_limits.csv) | Nine standalone businesses and time to sufficient automated delivery |

All field checks are synthetic evidence specifications. See [evidence and uncertainty](../evidence.md) and [business plan and adoption](../business-plan.md) for assumptions and sensitivity.
