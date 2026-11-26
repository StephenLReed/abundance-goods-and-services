# E-127 replays

All monetary values are constant 2026 U.S. dollars. Operator and supplier cash projections use 12% real, and the separate annualized capital sensitivity uses 9% real. From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The original likelihoods are read from the technical report's [archived source](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/drone-ski-lift/SL00-scenarios-replay.txt). [Series schedule](../series_assumptions.csv), [operators](../operating_assumptions.csv) and [suppliers](../suppliers.csv) are hypothetical commercial or engineering inputs.

| Output | What it covers |
|---|---|
| [Source forecast](source_probability.csv), [terminal and aircraft sizing](fleets_pads_and_traffic.csv), [hover density](density_and_hover.csv) | Original forecast, passenger and pad equivalents, ideal density and power comparisons |
| [National winter capacity](series_and_central_winter_capacity.csv), [fleet and terminals](series_standalone_procurement.csv), [lease and ownership economics](resort_seasonal_lease_and_capital.csv) | Illustrative series rollout, approval and weather counterfactuals, liquidity and procurement |
| [Markets](market_ceilings.csv), [operator cash](operator_cash.csv), [operator summary](operator_summary.csv) | True activity denominators and six ten-year paths each across five different operating propositions |
| [Supplier cash](supplier_cash.csv), [supplier summary](supplier_summary.csv) | Two adjacent commercial services with six demand and cost paths each |

The [acceptance scorer](../acceptance.py) evaluates actual local dated movements, unique paid completed passenger legs, clearance and individual chairlift heritage evidence. The sizing has no effect on passenger or flight approval.
