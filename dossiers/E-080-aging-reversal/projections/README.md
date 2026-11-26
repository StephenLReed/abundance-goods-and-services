# E-080 · Replays

Run **python -B model.py** in this dossier with Python 3.10 or later. The model reuses the E-079 calendar and shared repository CSV writer. Data are synthetic and all fiscal outputs use constant 2026 dollars.

| File | Contents |
|---|---|
| [reversal_outcomes.csv](reversal_outcomes.csv) · [clinical_calendar.csv](clinical_calendar.csv) | Eighteen principal scenarios and three timing sensitivities, with separate restoration, mechanism, surveillance and delivery gates. |
| [functional_contrasts.csv](functional_contrasts.csv) · [independent_trials.csv](independent_trials.csv) | Two comparators and lower functional bounds across years, trial scope and independent morbidity and safety checks. |
| [site_course_records.csv](site_course_records.csv) | Per-provider scope, offered slots, direct and completed routes, efficacy-trial exclusion and modeled distinct patient counts across the sites and states. |
| [business_annual.csv](business_annual.csv) · [business_summary.csv](business_summary.csv) · [queue_budget_annual.csv](queue_budget_annual.csv) | Six provider and separately attributed queue funding scenarios. Commercial revenue is conditional on fundable patient receipts. Each public queue budget equals the provider's identical modeled queue receipt before constraints. |
| [sponsor_research_annual.csv](sponsor_research_annual.csv) · [sponsor_research_summary.csv](sponsor_research_summary.csv) | Separate research cash, milestones and valuation. |
| [reachable_markets.csv](reachable_markets.csv) · [systemic_market_scope.csv](systemic_market_scope.csv) | Separate eligibility and channel assumptions underlying each treatment market scope. |

Trial and service outcomes depend on different calendar evidence. An example that clears a functional threshold can miss the payer or service threshold. Approval, signed provider release and matchable patient completion are needed for any point estimate of observed access.
