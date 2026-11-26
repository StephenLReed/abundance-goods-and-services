# E-123 projections

From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The estimates are in constant 2026 U.S. dollars with 9% real discounting for the owner program and 12% real discounting for suppliers. [Supplier assumptions](../assumptions.csv) and [owner assumptions](../owner_assumptions.csv) are independent business cases. The original forecast inputs come from the technical report's [archived source](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/remote-yacht-bridge/RB00-scenarios-replay.txt).

| Outputs | Contents |
|---|---|
| [Original forecast](original_forecast.csv) | Approved cases, independently ordered alternatives and early-AI conditionals |
| [Ship motion during delay](transit_distance_during_link_delay.csv), [bandwidth](visual_and_telemetry_bandwidth.csv), [link loss](shared_link_unavailability.csv), [staffing](staffing_and_overlap.csv), [port and fallback clock](timed_local_pilotage_and_fallback.csv) | Reproducible physical estimates, assumptions and sensitivities |
| [Fleet watch hours](five_hull_series_watch_requirements.csv), [owner costs](owner_bridge_program.csv), [owner summary](owner_2036_summary.csv) | Distinct marine oversight economics, deployment schedules and funding sensitivity for the five series yachts |
| [Supplier TAM](supplier_market.csv), [cash](supplier_cash.csv), [summary](supplier_2036_summary.csv) | Four separate customer propositions across six ten-year cases, including working capital and capacity limits |

[The acceptance scorer](../acceptance.py) uses approved passages and corresponding synchronized timelines. The synthetic mileages, times and staffing inputs are designed for sensitivity replays. For actual scoring use independently traceable records.
