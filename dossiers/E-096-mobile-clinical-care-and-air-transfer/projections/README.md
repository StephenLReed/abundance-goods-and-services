# Reproduce E-096

Run `python model.py` from the dossier directory. It uses the Python standard library and the portfolio's shared contract replay. [Assumptions](../assumptions.json), [Clinical and transfer model](../evidence_model.py), [Finance runner](../model.py), [Shared contract model](../../../portfolio/contract_model.py)

| Output | Contents |
|---|---|
| [Dock gates](dock_gates.csv), [Dock receipts](dock_receipts.csv) | Site, patient scope, clinical evidence, counts and operator or market receipts by modality |
| [Transfer gates](transfer_gates.csv), [Transfer samples](transfer_samples.csv) | Accepted full-clock results and selected component traces with fallback and failures |
| [Transfer threshold counts](transfer_clock_buckets.csv), [Transfer groups](transfer_groups.csv) | All eligible starts as denominator and completed qualifying trips by group |
| [Worlds](worlds.csv) | Branch resolution, matched incumbent, overlap and nested outcomes |
| [Clinical annual](dock_annual.csv), [Clinical summary](dock_summary.csv) | Fleet, scopes, commissioning, volumes and 2036 plus full-horizon economics |
| [Transfer annual](transfer_annual.csv), [Transfer summary](transfer_summary.csv) | Fare trips, fallback, crews, site, replacement and downtime economics |
| [Coordination annual](service_annual.csv), [Coordination summary](service_summary.csv) | Recurring vendor economics, acquisition, robotics delay and downturn |

The clinical utility and harm rows apply illustrative one-sided upper bounds to simulated historical matched samples. Test limits, clustering inflation, outcomes and evidence provenance require independent clinical calibration. Fleet utilization and finance use the distinct annual clinical cohorts. The transfer generator uses deterministic draws with a route-day weather factor, sampled straight-line distances and phase-level timing. Each scoped percentile uses nearest rank across all eligible starts. The token `over_threshold` marks infinite timing or an empty comparable cohort, distinguished by the denominator. Group and timing files use full trials, with selected trace examples in the samples file.

The operating rows are from 2031 and continue to the tenth year after the start flag, including any preceding zero years. Cash deducts operating spend, equipment and site capital, commissioning and working-capital changes. Clinical and transport end-of-year discounting uses a common 2031 start. Vendor startup is charged at year zero in the shared model. All cases use constant 2026 dollars, a 12% real discount rate and no terminal value. Projections represent specified scenarios with synthetic site and operating identifiers.
