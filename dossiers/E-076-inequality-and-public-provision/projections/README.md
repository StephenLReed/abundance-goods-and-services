# E-076 · Replays

Run **python -B model.py** in the dossier directory using Python 3.10 or later. The model requires no external packages or protected records. Monetary values use constant 2026 U.S. dollars and explicit simulated assumptions.

| File | Contents |
|---|---|
| [distribution_gates.csv](distribution_gates.csv) | Twelve scenarios, baseline and final cash and wealth metrics, guarded result, standardized service receipt and median cost effects. |
| [income_endpoints.csv](income_endpoints.csv) · [wealth_quarters.csv](wealth_quarters.csv) | Original and follow-up two-year windows for cash income and their underlying quarterly wealth metrics. The guard fallback is in the gate output. |
| [service_results.csv](service_results.csv) · [public_provider_budgets.csv](public_provider_budgets.csv) | New program use and value by essential service, and annual modeled provider expenses by funded plan. Household totals across categories can overlap. |
| [wealth_scale.csv](wealth_scale.csv) | Balance-sheet scale at a shared $230 trillion illustrative ending national wealth total. Keeps the top and bottom share gaps separate. |
| [public_annual.csv](public_annual.csv) · [public_summary.csv](public_summary.csv) | Eight ten-year plans including commissioning, annual grant and supplier costs, service and asset reach, proposed funding, gaps and discounted public costs. |
| [vendor_annual.csv](vendor_annual.csv) · [vendor_summary.csv](vendor_summary.csv) | Five ten-year scenarios for independent U.S. and export buyer activity, revenue net of discount, cash and capital requirements. |

The provision replay holds underlying costs, type and region fixed across older and newer rules within a scenario. Its median uses household ratios and includes zero-baseline records as zero. Service evidence bounds treat unobserved records as unknown in both directions.
