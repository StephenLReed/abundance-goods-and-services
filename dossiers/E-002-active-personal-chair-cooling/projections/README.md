# Reproduce occupied chair cooling and operating cases

Run `python -B model.py` from the dossier directory. It uses Python's standard library and the repository cohort model. [Assumptions](../assumptions.json) contains commercial terms and calendar timing. Primary field-style records are synthetic. Finance uses constant 2026 dollars.

| Replay | Contents |
|---|---|
| [Thermal climate results](thermal_climate_gates.csv), [Original occupied examples](thermal_original_examples.csv), [Thermal classification](thermal_scope_gates.csv) | Whole occupant heat, loaded air and input output, ventilation, actual integrated chilled air and separate latent branches. |
| [Human by condition](paired_human_by_climate.csv), [Human comparison gate](paired_human_gates.csv), [Original ratings](paired_human_original_examples.csv) | Independently paired original comfort and incomplete observed outcomes. |
| [Home offer results](home_offer_gates.csv), [Home conjunction](home_joint_gates.csv), [Original home episodes](home_original_examples.csv), [Reset observations](latent_recharge_observations.csv), [Joint certification](joint_certification.csv) | Independent scope, actual recurrence, condensation, use of cooling and thermal storage on the same paid hardware. |
| [Humidity and condensate](loaded_air_and_condensate.csv), [Heat and power](thermal_power_and_room_load.csv), [Finite storage](finite_store_capacity_and_reset.csv), [Owner costs](buyer_cost_sensitivity.csv) | Solve engineering and budget sensitivities without equating air-side watts and net occupant benefit. |
| [Source probabilities](source_forecast.csv), [National planning](household_adoption.csv), [By climate exposure](adoption_by_exposure.csv) | Source proof-likelihood replay and separate adoption figures built around the occupied denominator. |
| [High backcast](high_scope_backcast.csv), [Factory requirements](national_capacity_requirements.csv), [Other operators](provider_coverage.csv), [Sponsor funds](sponsor_funding.csv) | High stock, age and replacement assumptions, independent other supply and optional affordability funding. |
| [Markets](market_terms.csv), [Delivery and production limits](manufacturing_delivery.csv), [Operating cash](annual_cash.csv), [Cash summary](cash_summary.csv), [Compressor fixed-demand price](integrated_compression_price_boundary.csv), [Independent study funds](independent_study_funding.csv) | Ten actual modeled operating years after qualified opening, retained preopening costs, market scale and staged field funding. |

Actual releases require the independent evidence and approved scopes specified in [Evidence](../evidence.md).
