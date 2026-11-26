# E-044 quantitative replay

From the dossier directory, run `PYTHONDONTWRITEBYTECODE=1 python model.py` using Python 3.10 or later. The code uses the standard library and [the shared cohort model](../../../portfolio/contract_model.py). Inputs are [assumptions](../assumptions.json) and an [extract of Census deaths](../census_main_series.csv). The field and sample observations are synthetic, and all operator volumes and costs are planning cases.

| Output | Scope |
|---|---|
| [Original-family gates](field_results.csv), [family records](original_families.csv), [prompt audit](prompt_adjudication.csv), [authorization](permission_adjudication.csv) | Original per-service joint rates, distinct archives, genuine payment, authority, cadence, prompt outcomes and global incident failure conditions |
| [Source likelihoods](source_events.csv), [matched comparison](matched_comparison_examples.csv), [uncertainty and exposure](signal_and_error_examples.csv) | Original probability judgments, retrieval alternatives and simple independent-trial reference calculations |
| [National use replay](national_reach.csv), [example original adult weights and outcomes](original_adults.csv), [sample sizing](sample_sizing.csv) | Distinct population frame, independently verified uptake and one-sided bounds. The raw export is a subset. |
| [Adoption](national_planning.csv), [eligible denominator sensitivity](loss_population_sensitivity.csv), [scenario high](high_national_supply.csv), [distinct coverage](high_market_coverage.csv) | Conditional conversions, original adult denominator, archived-case intake and staffing under alternative retention requirements |
| [Market terms](markets.csv), [cash summary](financial_summary.csv), [ten-year annual cash](cohorts_and_cash.csv), [staffed capacity](staffed_capacity.csv) | Six embodiments under five cases with active case work and paid idle capacity, qualified physical savings and working capital |
| [Independent research funding](independent_study_budget.csv) | Field and original adult coverage costs |

The survey replay accounts for uncertainty in screening and auditing. It reweights opt-in audit draws within preliminary claim strata, treats missing eligibility and proof as partially identified and resamples regional clusters for one-sided bounds. Warmup years in financial tables carry a fixed fraction of launch cost. Each scenario then runs ten qualified years. All amounts are real 2026 dollars.
