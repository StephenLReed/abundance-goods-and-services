# E-036 replay

Run from this directory's parent with Python 3.10 or newer.

    PYTHONDONTWRITEBYTECODE=1 python model.py

The standard-library model uses the portfolio CSV helper. Clinical, device, patient, custodian and named-route examples are synthetic. Outcome rules are audit logic and do not instruct how to deliver any actual clinical treatment.

| Artifact | Scope |
|---|---|
| [Clinical outcomes](clinical_family_gates.csv), [qualifications](qualification.csv), [original episodes](example_original_episodes.csv), [programs](programs.csv) | Original routine, referral and escalation denominator, matched comparator, risk-standardized synthetic effect and payer/field gates. |
| [Custody](custody_controls.csv), [canaries](independent_canaries.csv), [requalification](requalify_after_breach.csv) | Separate evidence of actual export, consent, legal rescue and controlled recovery. |
| [National verification](national_verification.csv), [original examples](original_national_patients.csv), [national planning](national_planning.csv), [denominator](eligible_denominator_sensitivity.csv), [original plan controls](national_scope_controls.csv) | Eligible original active-plan cohort, actual weeks, scoped records and conservative unresolved mass. Rates separate comparable effectiveness, privacy, funding and activity. |
| [Study sizing](noninferiority_power.csv), [queue effects](handoff_queue.csv), [high staffing](strict_high_staffing_backcast.csv), [source probabilities](source_projections.csv) | Planning bounds and original forecasts with independent service scope and actual care. |
| [Markets](markets.csv), [staffing and capacity](quarterly_capacity.csv), [annual cash](annual.csv), [operator summary](operator_summary.csv), [standby cost](staff_availability_cost_stress.csv) | Five distinct paid paths with 90-day cohorts, qualified scope and care delivery hours. |
| [Sponsored cash](program_annual.csv), [program cases](program_summary.csv), [independent research costs](independent_study_budget.csv) | Supported access, authorized appropriations, original trained clinician capacity, and verification finance. |

The assessment samples whole patients and operating programs. Original cases survive rescue and missing routes. Approval of a genuine needed care action and failure of strict data custody can coexist for the same case. The facility timelines, risk, powers and terms in the replay are illustrative. Real trials need separate medical authority, data protection, safety and statistical validation. [Evidence](../evidence.md)
