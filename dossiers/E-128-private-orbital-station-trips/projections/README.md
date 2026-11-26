# E-128 projections

Values are in constant 2026 U.S. dollars with real discounting at 12% for commercial cash and 9% for owner requirements. From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

[Original probabilities](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/private-orbital-station-trips/OS00-scenarios-replay.txt) are read from the dossier's archived forecasts. Other projections use [series inputs](../series_assumptions.csv), [commercial cases](../commercial_assumptions.csv) and [support cases](../support_assumptions.csv).

| Output | Scope |
|---|---|
| [Original probabilities](approved_original_forecast.csv), [qualified planning volumes](adoption_and_hosted_cases.csv) | Separate source judgments and modeled assumptions for public and private trips |
| [Price capacity](price_and_guest_capacity.csv), [port use](port_day_and_safety_allocations.csv), [contiguous schedules](contiguous_visitor_slots.csv), [shared flight sponsorship](shared_mission_sponsor_and_fill_stress.csv) | Reproducible guest and fixed cost, return capacity, full docking windows, demand and sponsor sensitivity |
| [Market scope](addressable_scopes.csv), [ticketed cash](commercial_missions_ten_year_cash.csv), [ticketed summary](commercial_mission_summary.csv) | Five products across six ten-year deployment scenarios and prelaunch capital |
| [Supporting services](support_business_cash.csv), [summaries](support_business_summary.csv) | Twelve contract cases for independent booking and qualified operational assurance |
| [Hosted and limited paid guest funding](external_halo_guest_service_funding.csv) | Six-guest shared-flight high, full-flight cost allocation, dedicated charter, separately priced paid extension and delay, without external destination capital |

The [acceptance scorer](../acceptance.py) evaluates authorized real trips, observed roles, independently verified bookings and payments, and paired returns. Specific price caps use verified executed all-in CPI-U-adjusted prices.
