# E-057 · replay summary

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier. It uses only the Python standard library and the shared portfolio CSV helper. No region, project, valuation or release in the synthetic test is observed.

| Regional test, R01 2035 Q3 | Land relaxation | Compute relaxation | Firm-power relaxation | Energy-only margin |
|---|---:|---:|---:|---:|
| Depicted high | $5.89m | $8.41m | $0 | 3.10% |
| Grid stress | $0 | $0 | $10.81m | 4.40% |

The high lands on six **shared** quarters in a trio of original synthetic regions after 2035 Q2. A grid-stress market can meet the energy margin limit and still prioritize firm power. One high-case region-quarter with zero contracted compute remains unresolved in the primary measure even though a planned-quantity diagnostic is positive. The synthetic high energy-only example has 14.84% margin if assigned capacity revenues and incremental costs are included. [Regional replay](synthetic_regional_value.csv) · [Common duration](synthetic_duration.csv) · [Original cohorts](synthetic_original_projects.csv)

The central public register has $65.37m cash cost over ten years, with $36.53m present value. Central private NPVs are +$0.27m for site/compute and −$8.16m for firm-power/connection. The high funds all ten public-region engagements with $8.76m authority in 2036. [Ten-year cash](annual_funding.csv) · [Business plan](../business-plan.md)
