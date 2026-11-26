# Reproducing the passage and market analysis

Run `python -B model.py` from the dossier directory. It uses the Python standard library and shared portfolio cohort model. Parameter choices for markets and financial scenarios are in [assumptions.json](../assumptions.json). Field and population cases are synthetic. Modeled expenditures are real 2026 dollars.

| Replay family | Scope |
|---|---|
| [Field gates](original_field_gates.csv), [Original cases](original_field_examples.csv) | Original passage, blocked opportunities, chosen closing, independent ingress and egress, both fault modes and actual same-door operation. |
| [National joint cases](national_gate_replay.csv), [Weighted bounds](weighted_population_bounds.csv), [Original population examples](population_original_examples.csv), [Sample sizing](sampling_sensitivity.csv) | Weighted eligible approaches, withheld evidence and thresholds by setting and conjunction. |
| [Planning adoption](adoption.csv), [Subtype frame](approach_frame.csv), [Original forecast](source_forecast.csv) | Population vs fitted stock, effective first approach, and source case probabilities. |
| [First success chain](physical_first_outcome_chain.csv), [Rare negative risk](field_negative_frequency.csv) | Conditional first-success checks and modeled accumulation of rare negative failures. |
| [High production requirements](high_supply_backcast.csv), [Outside qualified supply](outside_supply.csv), [Vehicle turnover gap](vehicle_factory_turnover.csv), [Home funding](national_residential_funding.csv) | Industry scale, conditioned retention, added crew requirements, manufacturer-only ceiling and household payments. |
| [Addressable markets and terms](market_terms.csv), [Cash summaries](cash_summary.csv), [Annual cash](annual_cash.csv), [Capacity and reserves](capacity_and_warranty.csv) | Six offers, five scenarios, ten annual cash years, physical readiness, maximum delivery capacity and warranty commitments. |
| [Independent study](independent_study_budget.csv) | Field and national funding by original work unit. |

Actual acceptance depends on independent qualified hardware, real operations and evidence described in [Evidence](../evidence.md).
