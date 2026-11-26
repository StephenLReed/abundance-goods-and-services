# Reproducing the private visual cue analysis

From the dossier directory, run `python model.py`. The model uses the Python standard library and the repository's common account/cohort model. Inputs for adoption and finance are in [assumptions.json](../assumptions.json). Field, observer, and survey records are synthetic reproducibility fixtures. The commercial dates, rates, footprints and budgets are prospective assumptions.

| Replays | How to read them |
|---|---|
| [Field service](field_service.csv), [Original adults](field_original_adults.csv), [Cues](field_cue_samples.csv) | Operator independence, original enrollments and cadence, positive/negative requests, correction and prohibited disclosures for 20 examples. |
| [Observer bounds](masked_observer_bounds.csv), [Original samples](masked_original_samples.csv), [Exact power](observer_exact_power.csv) | Per-vantage upper limits, cluster sensitivity, one conservative treatment of unknown outcomes and finite independent-sample power. |
| [Handoff fixtures](private_handoff_fixtures.csv), [Availability](conditional_context_availability.csv) | Scope and fallback when a nearby output changes or is unavailable, and the maximum eligible fraction across illustrative contexts. |
| [Source forecast](national_forecast.csv), [Planning scenarios](national_planning.csv), [Scenario stages](national_by_stage.csv) | Separately spelled-out source threshold likelihood and bottom-up assumptions for base, central and the world depicted in the series. |
| [Population bounds](observed_population_bounds.csv), [Joint gate](joint_population_gate.csv), [Overlap](audited_population_overlap.csv), [Original survey examples](survey_original_examples.csv), [Sample sizing](national_sample_sizes.csv) | Two-phase outcome verification and its uncertainty, unobserved claims and nonuse, multichannel use and original-adult thresholds. |
| [High supply backcast](high_usage_capacity.csv), [Independent supply coverage](high_supplier_coverage.csv) | Original adults required, retention and qualified days, cross-operator overlap and further distribution required. |
| [Market terms](market_terms.csv), [Cohort and cash](cash_and_cohorts.csv), [Cash summaries](cash_summary.csv), [Operating capacity](operating_capacity.csv) | Six alternative businesses, five scenarios each and one further glasses-forward scenario. Cohorts reconcile yield, clinician hours, spares, working capital, expense, receipts and ten-year discounted cash. |
| [Lens price boundary](lens_price_boundary.csv), [Study budget](study_budget.csv) | Additional recurring revenue at fixed demand sufficient for zero NPV, and a separate field and national evidence budget. |

Use the operational definitions, observation scope and consent rules in [evidence.md](../evidence.md) to commission independent data before adjudicating the outcome.
