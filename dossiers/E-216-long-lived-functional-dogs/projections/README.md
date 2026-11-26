# E-216 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. Only Python's standard library and the [shared contract model](../../../portfolio/contract_model.py) are required.

- [Approved forecast](original_forecast.csv) reflects the published stage probabilities and alternatives in percentages.
- [Survivor sensitivity](survivor_sensitivity.csv) bounds actual cohort throughput under specified stocks and conditional survival. [Confidence examples](confidence_thresholds.csv) calculate exact one-sided binomial limits. [Study design sizing](study_design_sizing.csv) gives simple effect-detection reference counts.
- [2036 research](funded_evidence_2036.csv), [all research years](funded_evidence.csv) and [year ten](funded_evidence_year_10.csv) reflect five conditional programme budgets from [programme assumptions](../programme.csv).
- [Markets](market.csv), [commercial cash](commercial_cash.csv) and [summary](commercial_summary.csv) replay ten years of independent practice and institutional offers under six commercial cases from the [offer inputs](../offers.csv).
- [Acceptance](../acceptance.py) scores observed outcomes using dated identity and independent measurement. Scheduled enrollments, conditional funding and population targets are not observed clinical outcomes. Prices are constant 2026 dollars.
