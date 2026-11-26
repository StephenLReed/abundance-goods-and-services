# E-129 projections

Monetary accounts are in constant 2026 U.S. dollars. Use a 12% real discount for the commercial models. From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

Read the original [source likelihoods](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/cabin-steering-fins/CF00-scenarios-replay.txt), [series volumes](../series_inputs.csv) and [vendor scenarios](../offers.csv) separately. Business assumptions include conventional startup staffing and qualification, cost and delivery changes from actually accepted physical automation, and fee and continuing service leverage.

| Output | Contents |
|---|---|
| [Approved forecast](approved_probabilities.csv), [series cohorts](adoption_and_series_study.csv) | Approved statement probabilities and planning scenarios for tests and provisioning |
| [Fin and drag model](drag_and_fin_sensitivity.csv), [timing and stops](thrust_to_meet_timing.csv), [air flow and residuals](flow_and_residual_error.csv), [push-off and rotation](push_and_rotation_comparison.csv) | Independent simplified effects, with the relevant mass and environmental assumptions |
| [Commercial opportunities](market_by_product.csv), [cash](product_and_service_cash.csv), [summary](commercial_summary.csv) | Five offers and six independent ten-year rollout and financing cases |
| [Research and operation funding](research_and_deployment_funding.csv) | Four ten-year plans including test access, participant and flight scope, sponsor and operator support |

The [acceptance scorer](../acceptance.py) protects the boundaries between paired movement, measured force, controlled long traversal, terminal arrest and actual recurring provision. Physics and financial projections do not substitute for actual trial data.
