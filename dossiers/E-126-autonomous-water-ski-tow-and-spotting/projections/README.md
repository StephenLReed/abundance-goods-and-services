# E-126 replays

All money is in constant 2026 U.S. dollars. Discounting uses 12% real for venue and vendor cases and 9% real for private owner disbursements. From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The original forecasts are read from the report's [scenario replay](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/autonomous-water-ski-tow/WS00-scenarios-replay.txt). The scored source endpoint is separate from the planning volumes in [series assumptions](../series_assumptions.csv). Financial inputs are [venues](../venue_assumptions.csv) and [suppliers](../supplier_assumptions.csv).

| Generated files | Evidence or scenario |
|---|---|
| [Original forecast](original_forecast.csv), [reference volumes](series_and_reference_adoption.csv) | Approved probabilities and independent paid and private planning volumes |
| [Pre-response motion](movement_before_response.csv), [aircraft coverage](aircraft_coverage.csv), [detector sensitivity](detector_precision_sensitivity.csv), [trial evidence](observational_evidence_bounds.csv) | Quantitative engineering and evidence-size checks |
| [Venue cash](venue_cash.csv), [venue summary](venue_summary.csv), [site cofunding effects](site_coshare_and_pricing.csv) | Independent developed and ten-year operating paths, site capacity, retained staff and cost sharing |
| [Suppliers](supplier_cash.csv), [supplier summary](supplier_summary.csv), [market ceilings](market_ceilings.csv) | Different contract stock, initial sales and continuing costs for adjacent buyers |
| [Private family support](private_family_program.csv) | Required budget and independently enabled unpaid activity, including delayed robotics |

See [acceptance](../acceptance.py) for matched site, physical recovery, fitting and observer rules. Engineering calculations are conditional sizing tools and not operating guidance.
