# E-124 projections

All financial values are constant 2026 U.S. dollars. Financial scenarios use a 12% real discount rate. From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The [series targets](../series_assumptions.csv) and [product assumptions](../product_assumptions.csv) represent transparent estimates. The approved likelihood percentages are replayed from the report's [archived output](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/rigid-self-trimming-hang-glider/HG00-scenarios-replay.txt).

| Output | Contents |
|---|---|
| [Likelihoods](original_forecast.csv), [planform](planform.csv), [force balance](equilibrium_sensitivity.csv) | Original judgment, geometric bounds and theoretical load sensitivity. No airworthiness or operating approval follows from the calculations. |
| [Fleet and flight thresholds](flight_and_market_thresholds.csv) | Domestic delivery, site, pilot and use conditions separated by exact configuration |
| [Addressable market](addressable_market.csv), [manufacturer cash](manufacturer_cash.csv), [summary](manufacturer_summary.csv), [funding gap](funding_equivalents.csv) | Six hardware and supporting propositions in six ten-year paths, including early development, launch, retained support, production yield and robotics timing |
| [Club network](club_funded_program.csv) | Sixteen-site high target and two narrower networks, ten annual member, sponsor and uncovered costs for each operating case |

The [acceptance scorer](../acceptance.py) takes real release, signed flight and cumulative delivered configuration records. Forecast use counts remain inputs for planning and sensitivity.
