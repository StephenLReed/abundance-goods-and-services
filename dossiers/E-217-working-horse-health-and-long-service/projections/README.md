# E-217 replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier. It uses standard Python, the [shared contract model](../../../portfolio/contract_model.py) and the [E-216 exact confidence reference](../../E-216-long-lived-functional-dogs/acceptance.py).

- [Approved forecasts](approved_forecast.csv), [illustrative mortality and work exit](historical_risk_sensitivity.csv), [cohort limits](cohort_limits.csv) and [rare candidate sensitivity](independent_tail_candidates.csv) separate probability estimands and cohort conditionals.
- [Retirement reserve](retirement_reserve.csv) illustrates funding over different care commitments.
- [Market](market.csv), [cash flows](commercial_cash.csv), [2036 summary](commercial_2036.csv) and [ten-year summary](commercial_year_ten.csv) cover three separate offers under six commercial inputs. Use the [editable demand and unit assumptions](../offers.csv).
- [Programme assumptions](../programme.csv), [2036 results](programme_2036.csv), [annual cash](programme_cash.csv) and [year ten](programme_year_ten.csv) track readiness, cohort verification and retirement by use. Costs are constant 2026 dollars. The [scorer](../acceptance.py) uses observed records independently.
