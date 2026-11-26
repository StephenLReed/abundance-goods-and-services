# E-086 · Projection replays

Run the replay from the repository root.

```bash
python3 -B dossiers/E-086-illness-mortality-recovery/model.py
```

The replay reads [assumptions](../assumptions.json), uses a seeded [clinical outcome fixture](../national_outcomes.py), and reuses the [portfolio contract-cash model](../../../portfolio/contract_model.py).

| Output | Interpretation |
|---|---|
| [National gates](national_gates.csv) and [age and setting ledger](age_setting_account.csv) | Fourteen paired baseline and endpoint cases. Raw linkable rows include transfers that are then merged. Unobserved home episodes raise the possible count. Rates use a common standard. Crude count estimates use an illustrative 354 million residents and projected age composition. Mortality and morbidity bands are declared evidence tolerances in the replay. Fixed-diagnosis and ED one-sided evidence margins are scenario inputs. |
| [Injury evidence](injury_evidence.csv) and [regional allocation](injury_region_coverage.csv) | Three independently scored classes for every case at three timing thresholds. In each wave the latent severity is matched and visit schedules bound the sustained event date. An unobserved recovery gets bounds from zero to infinity. Death never counts as recovery. Safety uses a one-sided normal approximation to the difference in serious complication rates with separately imposed severe harm vetoes. |
| [Payer annual](public_annual.csv) and [summary](public_summary.csv) | Incremental care and audit costs for seven programs or financing stresses, including annual margins, recurring reserve, commissioning and home census load. Positive gap requires more authority or reduced cost. Present cost uses 4%. |
| [Vendor annual](vendor_annual.csv) and [summary](vendor_summary.csv) | Five cases for distinct U.S. and export accounts with cohort acquisition, churn, recurring outlays, capex and working capital. NPV uses 12% and a year-zero investment. |

The recovery calculation brackets synthetic cohort medians from individual timing intervals. Those intervals account for measurement spacing and missingness, and the synthetic geographic allocations verify data plumbing. National survey weights, linkage errors, cohort sampling uncertainty, detailed severe outcomes, ascertainment of late harms and competing-risk inference need empirical population data and a clinically reviewed analysis. Replace the age and cause approximations and effect coverage weights before evaluating population delivery. Cost, revenue and trial figures use separate denominators.
