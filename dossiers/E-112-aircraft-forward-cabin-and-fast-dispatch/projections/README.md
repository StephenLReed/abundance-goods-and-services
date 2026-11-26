# Reproduce E-112

Run `python -B model.py` in the [dossier directory](../README.md). It reads [the assumptions](../assumptions.json), [shared contract logic](../../../portfolio/contract_model.py) and [the E-110/E-111 ceiling](../../E-111-electric-ducted-fan-business-aircraft/projections/linked_e110_qualification_ceiling.csv). All cash is real 2026 dollars. Acceptance scenarios are synthetic and the probability replay transcribes the original source.

| Measure | Outputs |
|---|---|
| Cabin, timing and service | [Original probabilities](approved_forecast.csv) · [Cabin cases](original_cabin_examples.csv) · [Booking cases](original_bookings_examples.csv) · [Ground process](illustrative_departure_chain.csv) · [Cohort clustering](fifty_booking_date_clustering.csv) · [Count confidence](sample_interval_sensitivity.csv) |
| Physical and market scale | [Pressure](original_pressure_and_clear_area.csv) · [Clear sightline](original_approved_eye_sizing.csv) · [Adoption](us_deployment_and_bookings.csv) · [Series backcast](series_high_cabin_and_network.csv) · [Common aircraft](linked_aircraft_ceilings.csv) · [Provider gaps](lead_coverage_and_gaps.csv) |
| Offer and operating economics | [Market terms](market_terms.csv) · [Operator site cost](operator_site_unit_economics.csv) · [Financial summary](offer_summary.csv) · [Annual cash](ten_operating_year_cash.csv) · [Pre-approval](development_before_approval.csv) · [Qualified capacity](qualified_installation_capacity.csv) · [Independent program costs](original_segmented_program_budget.csv) |
