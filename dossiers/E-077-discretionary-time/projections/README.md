# E-077 · Replays

Run **python -B model.py** from the dossier directory with Python 3.10 or later. The model uses fixed-seed synthetic budgets and requires no external packages. Money outputs use constant 2026 U.S. dollars.

| File | Contents |
|---|---|
| [time_gates.csv](time_gates.csv) | Ten time allocation scenarios, contextual bounds, linked wanted-and-income bounds and alternative outcomes. |
| [activity_accounts.csv](activity_accounts.csv) | Mean primary minutes in each category with a separate modified leisure view. Original categories sum to 1,440 minutes. |
| [subgroups.csv](subgroups.csv) | Weighted comparisons by age, earnings band, starting employment, care and parenting. |
| [national_deployment.csv](national_deployment.csv) | Scenario-scale participants, released work and home hours, and an illustrative value of paid time. |
| [public_annual.csv](public_annual.csv) · [public_summary.csv](public_summary.csv) | Seven ten-year procurement budgets with distinct slots, availability, costs and aggregate gaps. |
| [vendor_annual.csv](vendor_annual.csv) · [vendor_summary.csv](vendor_summary.csv) | Five ten-year commercial cases, account activity, costs and discounting. |

Net homes and program slots are adult equivalents and can overlap across pathways. The simulated daily budgets are person-day averages. The primary retrospective requires empirical day weights and the stronger variant requires representative linked repeated observations or a validated correction.
