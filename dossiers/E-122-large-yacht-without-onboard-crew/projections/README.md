# E-122 projections

All modeled monetary amounts are in constant 2026 U.S. dollars. Real discount rates are 9% for owner disbursements and 12% for supplier cash.

From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The [owner inputs](../owner_assumptions.csv), [vendor inputs](../provider_assumptions.csv) and [series fleet assumptions](../series_assumptions.csv) are planning requirements and financial assumptions. The [archived evidence](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/large-yacht-without-onboard-crew) supplies the original range and industry proxy. It does not contain commercially binding yacht offers.

| Output | What it covers |
|---|---|
| [Original forecast](original_forecast.csv) and [historical market observations](historic_orderbook_inputs.csv) | Approved probabilities and frozen industry inputs |
| [Series fleet](fleet_and_passages_series_target.csv), [propulsion and hotel](propulsion_and_hotel_duty.csv), [battery reserves](battery_ride_through.csv), [response](shore_response_sensitivity.csv), [watch staffing](operator_staffing.csv) | Five-family physical requirements, duty cycles, hypothetical assistance and power estimates |
| [Owner TAM](owner_market_ceiling.csv), [hull operations](per_hull_unit_economics.csv), [owner outlays](owner_outlays.csv), [owner summary](owner_summary.csv), [fuel stress](variant_energy_price_stress.csv) | Owner-funded hull, installation, custody, operations, renewal and reserve costs. Includes six scenarios from design through the first ten modeled operating years for each of five embodiments. |
| [Supplier TAM](supplier_market_ceiling.csv), [supplier cash](supplier_cash_flow.csv), [supplier summary](supplier_summary.csv) | Hypothetical initial integration, support and service accounts in U.S. and export markets across six funding and timing cases |

The [acceptance scorer](../acceptance.py) consumes independently verified release, journey, occupancy and operational role data. Synthetic or anticipated movements do not enter the real-world endpoint.
