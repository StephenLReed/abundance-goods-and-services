# E-084 · Replays

Run **python -B model.py** from this directory using Python 3.10 or later. The model includes paired synthetic validation data, a distinct model of confirmed visits and conditional funding in constant 2026 dollars.

| Artifact | Contents |
|---|---|
| [validation_summary.csv](validation_summary.csv) · [decision_curves.csv](decision_curves.csv) | Independent sample and paired differences in discrimination, repeatability, calibration and decision benefit. |
| [national_visit_gates.csv](national_visit_gates.csv) · [regional_visit_records.csv](regional_visit_records.csv) | Workflow-confirmed fractions conditional on validation, confirmed qualified visits, raw bill rows, ownership, decision trace and missingness. |
| [validation_cash_annual.csv](validation_cash_annual.csv) · [validation_cash_summary.csv](validation_cash_summary.csv) | Separate decade of sponsor and study finance. |
| [payer_annual.csv](payer_annual.csv) · [payer_summary.csv](payer_summary.csv) | Ten-year clinical procurement, reporting and personnel across eight cases. |
| [vendor_annual.csv](vendor_annual.csv) · [vendor_summary.csv](vendor_summary.csv) | Five ten-year license scenarios, domestic and foreign demand, cost and return. |

The qualification and reach records are simulation outputs. Source studies and realistic procurement validate different parts of the design than the model's causal and adoption fixtures.
