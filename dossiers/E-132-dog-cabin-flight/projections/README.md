# E-132 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier root. The scripts use only Python's standard library and the shared [contract model](../../../portfolio/contract_model.py).

- [Approved forecast](approved_forecast.csv) preserves the filed conditional outcomes across constrained, central and fast forecasts.
- [Mechanics](mechanics.csv) gives dimensioned comparisons for a range of dog masses and imposed loads. [Welfare evidence limits](welfare_evidence_limits.csv) shows a simple independent-exposure upper bound for alternative sample sizes.
- [Commercial markets](commercial_markets.csv), [annual cash](commercial_cash.csv) and [commercial summary](commercial_summary.csv) replay three separately saleable offers with six commercial cases over 2027–2036.
- [Host and veterinary programme](host_and_veterinary_programme.csv) tracks capital, contracted route increments, readiness, approved patch branch and modeled remaining funding over ten years. No simulated readiness or scheduled mission counts as exposure. Review the [original programme assumptions](../programme_assumptions.csv) and [commercial inputs](../offers.csv) before changing scope.
- [Acceptance code](../acceptance.py) scores actual trip and companion identity, professional attestations and separate equipment and frequency results. All funds use constant 2026 dollars.
