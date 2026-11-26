# Replay E-110 cases

Run `python -B model.py` from the [dossier directory](../README.md). It reads [offer assumptions](../assumptions.json) and uses the repository [contract model](../../../portfolio/contract_model.py). Physical and operating test records are synthetic and separate from the [approved forecast replay](approved_forecast.csv). Cash is in real 2026 dollars.

| Measure | Outputs |
|---|---|
| Operational gates, adoption and service | [Synthetic original-leg evidence](original_service_acceptance.csv) · [U.S. fleet and active service](us_adoption_and_service.csv) · [High fleet backcast](series_high_fleet_backcast.csv) · [Provider coverage](provider_scope.csv) |
| Safety and charter sensitivities | [Concurrent staff pressure](illustrative_remote_intervention_overlap.csv) · [Zero-event exposure](zero_event_exposure_limits.csv) · [Operator unit economics](charter_unit_economics.csv) · [Ten-year charter cases](illustrative_charter_cash.csv) |
| Finance and practical delivery | [Program development budgets](strict_initial_program_budget.csv) · [Standalone market terms](market_terms.csv) · [2036 and ten-year summary](offer_summary.csv) · [Dated pre-authority spend](annual_preapproval_cost.csv) · [Commissioned production and capacity](qualified_production.csv) · [Ten operating years](annual_paid_cash.csv) |
