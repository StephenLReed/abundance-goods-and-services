# E-031 replay

Run with Python 3.10 or later from the dossier directory.

    PYTHONDONTWRITEBYTECODE=1 python model.py

The script uses standard-library code, the portfolio cash helper and E-133's high-case household supply file. It reproduces synthetic assessment records and conditional forecasts, with no actual personal data or observed future prevalence.

| Artifact | Purpose |
|---|---|
| [Original episodes](original_episode_examples.csv), [role days](role_examples.csv), [qualification](qualification_examples.csv) | Deterministic differences among same-adult first results, retries, scope opt-out, record quality, matched functional alternatives and separate ownership. |
| [Original panel examples](original_survey_examples.csv), [weighted thresholds](weighted_thresholds.csv), [subgroups](subgroup_screen.csv), [paired results](paired_architectures.csv) | Base and two-phase randomized inclusion weights, interval estimates and paired coverage differences. Scenario truth labels appear in the sample only if usable synthetic audit exists. |
| [National planning](national_adoption.csv), [high rollout](national_high_backcast.csv), [demography](census_denominator_sensitivity.csv), [matched overlap bounds](architecture_overlap.csv) | Conditional demand with independent original adult frame, high-specific activation and retention, and exploratory overlap bounds. |
| [Markets](markets.csv), [operating cash](annual.csv), [paid summary](paid_summary.csv), [admission](capacity_and_release.csv) | Six independent possible paid offers over ten operating years. The fixed, variable and cash dates reflect conventional and qualified physical work. |
| [Public operation](public_annual.csv), [public summary](public_summary.csv) | Separate funded inclusion with original adults, verified activity and cash and appropriations. |
| [Source forecast](source_forecast.csv), [analog fit](historical_analog_fit.csv), [case chain sizing](original_chain_sizing.csv), [survey sizing](national_survey_sizing.csv), [independent evidence budget](independent_audit_budgets.csv) | Dated forecasts, dated device analogs, stage yields, statistical design and audit logistics. |

Examples use a fixed 90-day window and independent labels within each workflow. The compact estimator resamples PSUs within design strata and recomputes calibration for randomized recontact and verification selected from reports both positive and negative. Unobservable selected outcomes retain weighted uncertainty. Live designs still require representative access, independent lower bounds, verified inclusion and actual device evidence. [Evidence](../evidence.md)
