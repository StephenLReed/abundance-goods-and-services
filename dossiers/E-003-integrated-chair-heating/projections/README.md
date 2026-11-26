# Reproduce occupied heating and the combination cases

Run `python -B model.py` from the dossier directory. It uses Python's standard library, the repository cohort model and the preceding E-002 [exposure inputs](../../E-002-active-personal-chair-cooling/projections/adoption_by_exposure.csv) as logically necessary upper bounds for same-chair cooling. The field and lab examples are synthetic and illustrate adjudication. Financial and budget figures are in constant 2026 dollars using [editable assumptions](../assumptions.json).

| Replay | Contents |
|---|---|
| [Original warmth measurements](warmth_original_examples.csv), [By zone and climate](warmth_by_climate_and_zone.csv), [Warmth gate](warmth_scope_gates.csv), [Independent settings](separate_zone_scope.csv) | Whole original hour, both local measures and whole body, uncertainty, contact scope and actual held-zone stability. |
| [Per-climate comfort](comfort_by_climate.csv), [Original rating examples](comfort_original_examples.csv), [Comfort conjunction](comfort_gates.csv) | Original precisely paired thermal comfort and adverse retention. |
| [Paid opportunities](original_paid_examples.csv), [Paid offers](paid_offer_gates.csv), [Paid conjunction](paid_conjunction.csv) | Two unrelated offers and each original household's evidence on complete warmth. |
| [Same-item original records](same_item_original_evidence.csv), [Same-item per-offer gates](same_item_offer_gates.csv), [Combined adjudication](certification_joint.csv) | Physically matched original controlled identity, five in each and actual E-002 thermal conditions through the horizon. |
| [Power and battery](use_and_battery_power.csv), [Duty and timer sensitivity](timer_and_full_hour_heat_sensitivity.csv), [Owner cost](mode_owner_cost.csv) | Power, elapsed duty and separate modeled whole-ownership conditions. |
| [Source forecast](source_forecast.csv), [Adoption](household_adoption.csv), [By climate](household_by_climate.csv) | Source likelihood, within-state dependence and household estimates. |
| [High scale](high_stock_backcast.csv), [Factory requirements](high_factory_requirements.csv), [Other providers](provider_home_coverage.csv), [Access costs](access_funding.csv) | Late active stock, capacity, production reuse and external financing. |
| [Markets](market_terms.csv), [Capacity and reserves](capacity_and_reserves.csv), [Annual cash](annual_cash.csv), [Cash summary](cash_summary.csv), [Independent proof funding](independent_evidence_budget.csv) | Six offers across five cases, ten operating years and separate qualification funding. |

Independent verification requirements are in [Evidence](../evidence.md).
