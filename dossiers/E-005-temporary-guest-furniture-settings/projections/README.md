# Replay instructions

From this dossier directory run `python -B model.py`. It reads [assumptions](../assumptions.json), the goal repo's shared cohort model and committed E-004 projections. Replay produces the same CSVs without reading any actual visitor data or calling external services.

| Output | What it demonstrates |
|---|---|
| [Departure checks](direct_departure_checks.csv) and [ordered manual comparison](ordered_manual_comparison.csv) | The external clock, ordinary closure, retention assurance, manual control and resource comparisons |
| [Original visit qualification](qualifying_original_visit_scope.csv), [original examples](original_registered_guest_visit_examples.csv), [maker by venue cells](maker_and_venue_cells.csv) | Synthetic per-visit outcomes in original fixed cohorts, including missing observations and receiver independence |
| [Technical forecast](forecast.csv), [thermal decay](thermal_neutral_decay.csv), [failure bounds](zero_failure_bounds.csv) | Original milestone probabilities and physical or statistical sensitivities |
| [Adoption](household_adoption.csv), [early home ramp](high_backcast.csv), [venue load](strict_venue_backcast.csv) | Evidence-led provisional conditions and capacity implied by the series high |
| [Provider supply](provider_qualified_supply.csv), [gap](high_provider_shortfall.csv), [sponsorship](sponsored_network_budget.csv), [study cost](independent_study_cost.csv) | Necessary supply outside modeled providers and direct commissioning or service cost |
| [Market terms](market_terms.csv), [annual cash](annual_cash.csv), [cash summary](cash_summary.csv), [hardware limits](hardware_output_and_tooling.csv) | Five standalone ten-year businesses and the effects of manufacturing readiness |

Synthetic fixture results describe proposed tests. External sources and any open questions about real deployments are in the [evidence](../evidence.md) and [business plan](../business-plan.md).
