# E-121 projections

All modeled monetary inputs and outputs are in constant 2026 U.S. dollars. Discounting uses real rates.

From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The model reads [national case inputs](../scenarios.csv), [commercial inputs](../commercial_assumptions.csv), and the approved report's [archived source observations](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/overnight-sleeper-pods). Prices, national occupied counts and route order are assumptions for the portfolio model. Approved forecast probabilities are replayed from their archived output. Direct hardware and energy specifications can change through the applicable carrier and approvals.

| Generated archive | Interpretation |
|---|---|
| [Original forecast](source_forecast.csv) | Inclusive, nested and ordered original probabilities |
| [Schedule observations](source_schedule_snapshot.csv) and [historical passenger totals](source_ridership.csv) | Frozen prior observations, with different counting boundaries from scored occupied berths |
| [National scenarios](national_cases.csv) and [station-pair allotments](pair_allocations.csv) | Physical operated capacity by service line and modeled product, with explicit shares of each overlapping segment pool |
| [Route TAM](addressable_route_market.csv) | Planning denominators and gross ticket opportunity with no duplicate-market summation |
| [Service summaries](service_summary.csv), [yearly cash](service_cash_flow.csv) and [financing gap](ten_year_funding_gap.csv) | Six operating and approval scenarios for each of three embodiments, from initial development through ten years following the modeled commercial gate. Receipt equivalents hold paying load fixed. |
| [Supplier and booking economics](interior_and_inventory_cash_flow.csv) | Six ten-year cases each for certified physical interiors and regional inventory orchestration using the common portfolio contract model |

[Acceptance code](../acceptance.py) takes canonical schedules, approvals, operation records and boardings. It returns unresolved for insufficient evidence under the defined data requirements. It does not load simulated bookings as 2036 observations.
