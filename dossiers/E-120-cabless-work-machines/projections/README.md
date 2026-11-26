# E-120 projections and replays

All modeled monetary inputs and outputs are in constant 2026 U.S. dollars. Discounting uses real rates.

From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

[assumptions.json](../assumptions.json) supplies case, finance and national scenario assumptions. [equipment_assumptions.csv](../equipment_assumptions.csv) and [services_assumptions.csv](../services_assumptions.csv) describe the separate businesses. The activity proxy replay reads the original archived [CW00 source observations](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/cabless-work-machines/CW00-observations.csv) by default. [adoption.py](../adoption.py) contains the approved probability replay and independent task-market ramps. [operations.py](../operations.py) calculates capital, hours, labor coverage, coincident intervention and unit-output checks. [acceptance.py](../acceptance.py) checks synthetic delivered machines and measured work. The 2036 volumes, prices and operations in the generated economics are estimates or scenario requirements. Fixtures are synthetic.

| Files | Contents |
|---|---|
| [Forecast](approved_forecast.csv), [sector probability](approved_sector_probabilities.csv), [national adoption](sector_by_sector_reach.csv) | Original forecast tracks, conditional and aggregate outcomes, independent business paths by sector, scope and site count |
| [Series ramp](series_delivery_ramp.csv), [market overlap](same_scope_vendor_coverage.csv), [series capital](series_national_asset_and_site_capital.csv) | Gross starts, yield, physical factory capacity, same-scope delivery overlap, anchor site spending and hours |
| [Equipment TAM](equipment_market.csv), [equipment cash summary](equipment_summary.csv), [equipment development](equipment_development.csv), [equipment ten-year cash](equipment_ten_year_cash.csv) | 16 hardware, retrofit and verification offers across six paths, including prelaunch cash and discounted cash |
| [Service TAM](service_market.csv), [service cash summary](service_summary.csv), [service development](service_development.csv), [service ten-year cash](service_ten_year_cash.csv), [sensitivity](service_output_and_price_sensitivity.csv) | Five operated service cases with annual completions, paid volumes, input capex, output sensitivity and cash |
| [Activity proxies](actual_activity_proxies.csv), [asset energy](compact_equipment_energy.csv), [production scale](independent_build_and_qualification_scale.csv), [staffing economics](incremental_labor_and_payback.csv), [concurrent recovery](simultaneous_staff_and_recovery.csv), [last-mile economics](sidewalk_lease_and_output_economics.csv) | Primary-source activity measures, production and break-even calculations, and supervision planning |
| [Demonstration](ten_year_cofunded_safety_demonstration.csv), [score fixtures](synthetic_sector_fixtures.csv) | Three co-funded ten-year demonstration schedules and synthetic boundary checks |
