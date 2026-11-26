# E-081 · Replays

Run **python -B model.py** in the dossier with Python 3.10 or later. Survey results are fixed-seed synthetic data. The life table extract is published age-specific SSA projection data, with the age-120-plus model identified separately. Budgets are constant 2026 U.S. dollars.

| File | Contents |
|---|---|
| [national_belief.csv](national_belief.csv), [independent_survey_points.csv](independent_survey_points.csv) and [survey_strata.csv](survey_strata.csv) | Ten synthetic scenarios across 120, 130 and 140, with two independent samples, exact status categories, standardized weights, independent-sample bounds and compatibility tests. |
| [actuarial_reference.csv](actuarial_reference.csv) | Past projection vintages, native male and female results and distinct tail sensitivities. |
| [hazard_thresholds.csv](hazard_thresholds.csv) · [independent_survival_stress.csv](independent_survival_stress.csv) | Required magnitude to approach a population median under risk, duration and coverage scenarios. |
| [retirement_horizons.csv](retirement_horizons.csv) | Deterministic cost examples under several horizons and real discount rates. |
| [public_annual.csv](public_annual.csv) · [public_summary.csv](public_summary.csv) | Government and independent commissioning costs, modeled funds and ten-year totals. |
| [vendor_annual.csv](vendor_annual.csv) · [vendor_summary.csv](vendor_summary.csv) | Ten-year channel business cases and returns. |

Expressed expectation, objective 1986 cohort projection and money needed for a chosen expense horizon use independent fields. No public information program is assumed to produce the scenario exposure or subjective response used to size the high.
