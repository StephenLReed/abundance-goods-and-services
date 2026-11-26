# E-079 · Replays

Run **python -B model.py** in the dossier with Python 3.10 or later. The program uses hypothetical sufficient statistics, clinic rollouts and explicit cost assumptions in constant 2026 U.S. dollars. No patient data, validated treatment effects or legally authorized clinical use are supplied by the fixture.

| Artifact | Contents |
|---|---|
| [outcome_gates.csv](outcome_gates.csv) · [candidate_calendar.csv](candidate_calendar.csv) | Date, receipt, practical 90-day access and clinical gates for 18 scenarios, including independent misses. |
| [clinical_trials.csv](clinical_trials.csv) · [functional_domains.csv](functional_domains.csv) · [event_classes.csv](event_classes.csv) | Independent synthetic trial statistics, simultaneous functional contrasts, first-year checks, separate named events and harm arithmetic. |
| [regional_service.csv](regional_service.csv) | Starts, distinct completion, surveillance and capacity for nine Census divisions. Site and demand assumptions are not official. |
| [research_cash.csv](research_cash.csv) · [research_summary.csv](research_summary.csv) | Separate decade of research, enrollment, observation and site and quality finance at 12% discount. |
| [payer_annual.csv](payer_annual.csv) · [payer_summary.csv](payer_summary.csv) | Eight payer alternatives including ordinary prevention, assumed fallback, budget and uptake constraints, late high-touch completion and ten-year cost. |
| [vendor_annual.csv](vendor_annual.csv) · [vendor_summary.csv](vendor_summary.csv) | Five private projections in addition to clinical and payer finance. |

Physical capacity figures remain conditional until clinical approval, enforceable funding, access and validated site operation. Instance dates do not assert a future regulatory decision. The 2036 cutoff experience and any continuing service in later fiscal years are distinct.
