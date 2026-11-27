# Projection replay

Run `python -B model.py` from this dossier. The model uses the Python standard library and the portfolio account model. Inputs are [offers.csv](../offers.csv) and [programme.csv](../programme.csv). Values are constant 2026 dollars.

- [Scoring plan](scoring_plan.csv), [main sensitivity](comparison_sensitivity.csv), [compute sensitivity](independent_compute_sensitivity.csv) and [subgroup power](subgroup_planning_power.csv) show planning effect sizes and approximate uncertainty.
- [Forecast](approved_forecast.csv) replays the source forecast independently of the investment cases.
- [Programme cash](programme_cash.csv), [2036 cut](programme_2036.csv) and [ten-year cut](programme_year_10.csv) show support, capacity, administration, sponsorship and residuals.
- [Commercial cash](commercial_cash.csv), [2036 cut](commercial_2036.csv), [ten-year cut](commercial_year_10.csv) and [TAM](markets.csv) show recurring contracts and cash by offer and condition.

The separate [acceptance checker](../acceptance.py) computes realized outcomes once original records and independent certification are available.
