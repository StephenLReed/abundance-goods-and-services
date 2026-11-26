# E-043 quantitative replay

From this dossier's directory, run `PYTHONDONTWRITEBYTECODE=1 python model.py` using Python 3.10 or later. Everything uses the standard library and the repository's [shared cohort operator](../../../portfolio/contract_model.py). [Assumptions](../assumptions.json) specify launch, cohort sizes, retention, pricing, eligibility, financing and automation dates. Survey, continuity and market cases are deterministic synthetic exercises. There are no personal records here.

| Output | Quantitative purpose |
|---|---|
| [Source events](source_events.csv) | Original probabilities and ordered alternatives |
| [Continuity controls](continuity_controls.csv), [synthetic visit receipts](original_visit_examples.csv), [memory permissions](memory_authorization_examples.csv), [availability](commercial_availability_examples.csv) | Exact calendar and same-adult gates, successful and failed model updates, active grant authority, missing assessment and full-period commercial availability |
| [Original use frame subset](use_example_originals.csv), [use results](survey_use.csv) | Three illustrative worlds, one cluster per stratum, reweighting and verified/unresolved bounds |
| [Recognition frame subset](recognition_example_originals.csv), [recognition results](survey_recognition.csv), [other judgments](separate_social_constructs.csv) | Separate independently weighted factorial arms, prior user stratum, approval, marriage, consciousness and infidelity scope |
| [Threshold pairs](paired_national_thresholds.csv), [matched alternative activity](matched_path_examples.csv) | Separate marginal bounds for all threshold pairs, wording robustness, original-adult alternatives and order |
| [2036 national adoption](national_planning.csv), [high uptake milestones](depicted_high_backcast.csv), [high market overlap](high_distinct_market_coverage.csv), [high workload](high_compute_workload.csv) | Conditional funnels, separate recognition, annual high intake, multiple providers and service loading |
| [Sizing](sample_size_scenarios.csv), [independent study costs](independent_study_budget.csv) | Power and coverage scenarios and scope of funded research |
| [Market units](markets.csv), [cash summary](financial_summary.csv), [annual cohorts and cash](annual.csv), [capacity](delivery_capacity.csv) | Seven embodiments, ten operating years each under five cases, preopening costs, staffed capacity, robotics timing and financial sensitivity |

The use replay keeps original strata and primary units, stratifies audit selection by claim or reach status, calibrates inverse selection weights to original subgroup coverage, and resamples primary units within strata. The recognition replay independently assigns A/B and label direction equally within those units. Use and recognition are coupled only in the event score. The conservative endpoint includes possible positives among unverified people in the upper bound. The raw exports are example clusters. Rerunning the code generates the full internal deterministic frames. [Study assumptions and synthetic results](../evidence.md)
