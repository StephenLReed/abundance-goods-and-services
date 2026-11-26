# E-046 quantitative replay

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier with Python 3.10 or later. It uses the standard library, [shared cohort model](../../../portfolio/contract_model.py), and [E-031's individual fleet logic](../../E-031-personal-fleet-reach/fleet.py). [Assumptions](../assumptions.json) and [extracted observations](../source_inputs.csv) contain scenario parameters and demographic inputs.

| Output | Scope |
|---|---|
| [Field checks](program_checks.csv), [first replies](first_response_examples.csv), [household outcomes](household_outcomes.csv) | Synthetic original eligible offers and dyads, first-response measurement, authorization and safe outcomes |
| [Source forecast](original_source_forecast.csv), [single-check reliability](first_attempt_reliability.csv), [shared failure](shared_failure_stress.csv) | Original forecast, conditional reliability stages, and two-route redundancy under shared faults |
| [Eligibility denominator](national_household_denominator.csv), [adoption](national_adoption.csv), [age-specific inputs](adoption_by_age.csv) | Covered household size and modelling of exact and alternative uses separately |
| [Original probability frame subset](household_survey_example.csv), [weighted reach](weighted_reach.csv), [sample sizing](sample_sizing.csv) | Original weights, preliminary scope, sampled evidence, eligibility, coverage bounds and strata |
| [Series high deployment](series_high_backcast.csv), [cross-vendor coverage](market_diversification.csv) | Retained and new originals, device acquisition and replacements, distinct household reach |
| [Markets](markets.csv), [2036 operations](operators_2036.csv), [annual cash](cash_and_cohorts.csv), [capacity](delivery_capacity.csv) | Six embodiments and five cases with ten years each, hardware yield, reserved units, delivery and automation timing |
| [Independent field and national budget](study_budget.csv) | Appropriations for protocol, participation and independent field and population adjudication |

Episode records are pseudonymous synthetic fixtures without physical locations or family information. The independent population simulation uses synthetic primary units, age and prior preliminary response strata and optional verification. Commercial values are planning results in constant 2026 dollars and are contingent on separately evidenced operating capacity.
