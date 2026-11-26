# Replay E-111 projections

Run `python -B model.py` in the [dossier directory](../README.md). The model reads [its assumptions](../assumptions.json), the [shared contract accounting](../../../portfolio/contract_model.py) and the registered [E-110 ceiling](../../E-110-cockpit-free-business-aircraft/projections/series_high_fleet_backcast.csv). Cash is in real 2026 dollars. Measurement examples are synthetic and the original milestone replay transcribes the approved study.

| Measure | Outputs |
|---|---|
| Original scope and adoption | [Approved forecast](approved_forecast.csv) · [Original flight scenarios](synthetic_service_examples.csv) · [Independent cabin test scenarios](synthetic_cabin_examples.csv) · [U.S. fleet](us_full_and_conditional_adoption.csv) · [High backcast](series_high_backcast.csv) · [E-110 ceiling](linked_e110_qualification_ceiling.csv) · [Provider gaps](lead_provider_and_scope_gap.csv) |
| Physical mission and market operation | [Trip and reserve](loaded_mission_and_reserves.csv) · [Source mass and heat](source_and_architecture.csv) · [Battery range](battery_only_range.csv) · [Airport, demand and pack cost](airport_recharge_and_pack_use.csv) · [Fuel](fuel_delivery_sensitivity.csv) · [Block-hour economics](operator_block_hour_economics.csv) |
| Business and infrastructure | [Market terms and TAM](market_terms.csv) · [Summary](offer_summary.csv) · [Ten paid years](annual_paid_cash.csv) · [Preapproval development](preapproval_development_cash.csv) · [Source programs](source_program_development_cost.csv) · [Aircraft and energy support](qualified_source_and_production_capacity.csv) · [Funded interfaces](funded_independent_airport_capacity.csv) |
