# Reproduce E-020

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier directory with the Python standard library. [Inputs](../assumptions.json), [Qualification replay](../qualification.py), [Main replay](../model.py), [Shared institutional finance](../../../portfolio/contract_model.py)

| Output | Scope |
|---|---|
| [Regions](region_results.csv), [Safety](safety_controls.csv) | Synthetic exposed and missing original area, CIEDE2000 instrument summaries, crisp landmark displacement and fault tests |
| [Households](household_trials.csv), [Home gates](home_gates.csv), [Offer gates](offer_gates.csv) | Original assigned receipts, direct inspection, retained denominator and ownership and paid-use counts |
| [Qualification](qualification.csv), [Elapsed](elapsed.csv), [Worlds](worlds.csv) | Same-device outcomes, task and whole-user clocks and ordered outcomes |
| [Sizing bounds](bounds.csv), [Package budget](package_budget.csv) | Geometry, motion, propagation sensitivity, phantom material, zero-detection and power examples |
| [Annual cash](annual.csv), [Summary cash](summary.csv), [Markets](markets.csv) | Ten operating years by product and alternative, including staffed, downstream, cost and delayed-release conditions |
| [Adjacent annual](adjacent_annual.csv), [Adjacent summary](adjacent_summary.csv) | Independent product and component quality business |
| [E-098 deployment comparison](comparison_e098.csv) | Existing E-098 industry high against standalone qualified high using separate timeframe assumptions |

Weighted facial tiles in the synthetic test use equal original areas within a regional map. Color values stand in for calibrated instrument CIEDE2000 readings. The script computes per-region percentiles on original tiles, with adverse values for missed areas. Real tests require independently calibrated measurements and fixed physical weights. Safety rows use illustrative independently qualified limits as a fraction of the actual tolerance, an input which must be justified for each product and zone by suitable testing. Original cohorts are synthetic. Complete envelopes and physical claims require direct validation.

The trial file contains all principal scenario traces and sampled control homes; aggregates run over all original homes. Timing summaries condition on observed reveals and give the count from the original cohort. Safe stops and unresolved observations still fail their original qualification gate. Whole-user cost and treatment time remain separate. Fit is allowed earlier only for the fitted comparator.

Financial cases are real 2026 dollars, discounted at 12% with ten operating years. Capital needs are shown both at annual boundaries and under an earlier outlay sensitivity. Scheduled late release starts ten operating years after delay and retains the original development-date discount. Standalone repeat households, installed devices, paid refills and projected industry scale are different measures.
