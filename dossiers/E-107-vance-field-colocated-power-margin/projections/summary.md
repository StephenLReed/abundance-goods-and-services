# E-107 replay

Cash in real 2026 USD. The main cash case uses a paired seasonal PV trace and observed 2025 settlement timing. Qualifying forecast screens require independent contract and field evidence.

| Offer | Case | 2036 PV reaching compute | Premium over best feasible export $/MWh | Matched remote difference $/MWh | 2036 revenue $bn | 10-year NPV $bn | Peak cash gap $bn |
|---|---|---:|---:|---:|---:|---:|---:|
| firm_colocated | base | 43.3% | -264.62 | -15.96 | 1.70 | -8.77 | 15.83 |
| firm_colocated | central | 48.8% | -39.80 | -11.28 | 6.36 | -10.54 | 18.46 |
| firm_colocated | depicted_high | 63.9% | 191.30 | 1.30 | 388.39 | -89.46 | 306.39 |
| firm_colocated | downside | 39.9% | -454.88 | -21.37 | 0.51 | -7.62 | 13.90 |
| firm_colocated | robotics_delay | 49.8% | -86.38 | -13.54 | 5.76 | -11.48 | 20.53 |
| firm_colocated | depicted_robotics_delay | 64.1% | 112.02 | -2.50 | 334.07 | -193.57 | 351.86 |
| flexible_hybrid | base | 32.0% | -329.21 | -6.51 | 1.08 | -9.18 | 16.70 |
| flexible_hybrid | central | 37.5% | -217.47 | -2.56 | 3.73 | -13.80 | 24.86 |
| flexible_hybrid | depicted_high | 53.0% | -166.72 | 8.75 | 202.73 | -394.85 | 713.06 |
| flexible_hybrid | downside | 28.6% | -467.88 | -9.61 | 0.36 | -7.47 | 13.66 |
| flexible_hybrid | robotics_delay | 38.6% | -271.27 | -2.73 | 3.35 | -14.29 | 26.08 |
| flexible_hybrid | depicted_robotics_delay | 53.2% | -243.37 | 8.10 | 174.56 | -449.09 | 750.68 |
| export_only | base | 0.0% | -17.25 | -17.25 | 0.11 | -2.68 | 4.77 |
| export_only | central | 0.0% | -17.25 | -17.25 | 0.20 | -4.50 | 8.00 |
| export_only | depicted_high | 0.0% | -17.26 | -17.26 | 7.08 | -113.24 | 173.01 |
| export_only | downside | 0.0% | -17.25 | -17.25 | 0.07 | -1.94 | 3.44 |
| export_only | robotics_delay | 0.0% | -17.25 | -17.25 | 0.17 | -4.41 | 7.92 |
| export_only | depicted_robotics_delay | 0.0% | -17.25 | -17.25 | 6.04 | -115.04 | 173.26 |

Regional PV management TAM proxy at the 2025 ERCOT rating and illustrative DC uplift: 48.68 GW-DC equivalent and $3.81bn/year modeled energy value.

Initial serviceable project: 5.6 GW-DC and $438m/year modeled PV energy value.

Input SHA-256 digests

- `8a1e6aaafeb68df8ca460c6f63dec945c96e89fb97f38c0016c4a86e8d9383e3` for `sources/vance-field-colocated-value/VM01-ERCOT-West-and-Houston-intervals-2021-25.csv.gz`
- `66ac0cf8f9e788b4fec3f00340f262e96ac25d62bb0bc78b61c4141479b851d7` for `sources/vance-field-firm-power/VP01-PVGIS-central-2015-23.json`
