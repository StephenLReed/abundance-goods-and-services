# E-088 · Projection replays

Run the replay from the repository root.

```bash
python3 -B dossiers/E-088-natural-aging-identity/model.py
```

- [Gates](gates.csv) scores 15 conditional cases across eligible offers, durable refusal, unprompted recognition, community reach and audited cohort overlap. A prompted or uncertain recall instrument leaves recognition unresolved when the other condition is not independently below the threshold.
- [Clinical funnel](clinical_funnel.csv) allocates candidate slots to quarters, applies as-of clinical readiness, timing, uniqueness and sample income-and-cost affordability and budgets a maximum top-up. It then applies scenario rates for initial values refusal, eligible reconfirmation and expected starts. Quarter midpoints stand for synthetic offer and initial refusal dates. Income strata, division counts and usable slot fractions are planning assumptions. Field adjudication requires observed individual dates, reasons and travel-inclusive net costs.
- [Public annual](public_annual.csv) prices six program or stress designs over 2031–40 in constant 2026 dollars. Expected payout assumes starts are proportionate to present commitments across affordability strata. The maximum commitment is shown independently. The cost stress represents higher support cost at the same qualifying offer scope. The public lines cover offer navigation, incremental affordability, independent evidence, communities and support.
- [Vendor annual](vendor_annual.csv) and [vendor summary](vendor_summary.csv) replay five scenarios for the broader provider decision-service offer. They use signed-account hypotheses and 12% discounted cash, including initial investment and working capital.

Poll intervals are Wilson approximations with effective sample size, a stand-in for provider-supplied weights, clustering and coverage checks. The overlap replay multiplies the within-respondent lower bound by covered response share and allows all missing respondents and uncovered people to qualify for the upper bound. Evidence-grade evaluation calls for independently weighted samples, uncertainty from frame coverage, validated questions and a real-date eligibility ledger.
