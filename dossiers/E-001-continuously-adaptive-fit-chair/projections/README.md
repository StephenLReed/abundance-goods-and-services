# Reproduce the occupied Fit Chair analysis

Run `python -B model.py` from the dossier directory. The model uses Python's standard library and the shared portfolio cohort model. The measured-use and acceptance cases are synthetic and illustrate adjudication, hardware evidence requirements and original denominators. [Commercial inputs](../assumptions.json) records the projections in constant 2026 dollars.

| Replays | Scope |
|---|---|
| [Bench geometry](bench_geometry.csv), [Original transitions](bench_transition_examples.csv), [Transition rates](bench_transition_margins.csv), [Bench scope](bench_scope_gates.csv) | Three occupied-zone measurement, independent datum, shape, stiffness, coupling and held-out improvements. |
| [Fit and comfort bounds](comfort_gates.csv), [Subgroups](comfort_group_diagnostics.csv), [Original intervals](comfort_original_examples.csv) | Matched initially fitted and external reference cases, original observations and lower-bound proof. |
| [Paid offer](paid_offer_gates.csv), [Paid joint result](paid_joint_gates.csv), [Original home use](paid_original_examples.csv), [Original durability samples](quiet_original_units.csv), [Durability verdict](quiet_and_durability_gates.csv), [Joint status](joint_qualification.csv) | Original households, stability, vendor independence, controlled and actual duration and the main or expanded acceptance cases. |
| [Source forecast](source_forecast.csv), [Planning](adoption.csv), [By income](adoption_by_income_rank.csv), [Milestones](series_high_backcast.csv), [All-stock scenario](all_chair_stock_sensitivity.csv) | Source event outcomes and scenario household and chair stocks, distribution and multiple active units. |
| [National capacity](production_sensitivity.csv), [Outside supply](high_provider_coverage.csv), [Experience and cost](experience_curve.csv), [Access funding](national_access_funding.csv), [Ownership](ownership_cost.csv), [Duty and power](fit_power_and_duty.csv) | Independent capacity, service and national support assumptions. |
| [Commercial markets](market_terms.csv), [Timed manufacturing capacity](manufacturing_capacity.csv), [Annual cash](annual_cash.csv), [Cash summary](cash_summary.csv), [Study budget](independent_study_budget.csv) | Six offers, five conditions and ten operating years. Separately report independent verification funding. |

Reuse actual test results only for the corresponding original evidence and verified offered hardware. [Evidence and verification](../evidence.md)
