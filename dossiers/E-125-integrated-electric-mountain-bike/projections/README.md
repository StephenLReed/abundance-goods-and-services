# E-125 projections

Values are in constant 2026 U.S. dollars with a 12% real discount rate. From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The approved dossier's [sizing and forecast archive](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/integrated-electric-mountain-bike/MB00-sizing-replay.txt) supplies the original likelihoods and reference assumptions. [National lines](../national_line_assumptions.csv), [product assumptions](../product_assumptions.csv) and [service assumptions](../service_assumptions.csv) describe model inputs. They represent business scenarios and explicit quantities by commercial and regulatory scope.

| Output | Contents |
|---|---|
| [Approved likelihoods](original_forecast.csv), [climb energy](climb_energy.csv), [rear lift sensitivity](axle_geometry.csv) | Original forecasts and theoretical comparison sweeps |
| [National projected adoption](national_adoption.csv), [factory starts](series_high_production.csv), [concentration](series_high_supplier_loss.csv) | Different national scope counts and series-scale inputs by bike line |
| [Product TAM](product_market.csv), [individual cash](product_cash.csv), [product summary](product_summary.csv) | Five products and six finance and market scenarios each |
| [Service TAM](service_market.csv), [service cash](service_cash.csv), [service summary](service_summary.csv) | Six ten-year forecasts each for OEM and retail or fleet service, with development and operating cash |

The [acceptance scorer](../acceptance.py) tests independent delivery and matched configuration evidence. Its geometry and formula replays establish no operating or product certification limit.
