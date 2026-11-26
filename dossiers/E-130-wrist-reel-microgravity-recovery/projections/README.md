# E-130 replays

All cash is in constant 2026 U.S. dollars. Commercial scenarios use 12% real discounting. From this directory's parent run:

```sh
PYTHONDONTWRITEBYTECODE=1 python model.py
```

The [original forecast](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/wrist-reel-microgravity-recovery/WR00-scenarios-replay.txt), [commercial input table](../offers.csv) and [series inputs](../series_assumptions.csv) have independent scopes.

| Output | Contents |
|---|---|
| [Approved odds](original_forecast.csv), [adoption and planned use](series_and_adoption.csv) | Forecast, separate assistance and unequipped cases, and the twenty-couch planning target |
| [Initial payout](payout_and_initial_recoil.csv), [arrival and arrest](independent_arrest_sizing.csv), [rotation](offset_rotation.csv), [test floor sensitivity](scenario_probability_of_passing_ten_attempts.csv) | Calculated physical and sample sensitivity tables |
| [Market size](commercial_markets.csv), [ten-year cash](commercial_cash.csv), [commercial summary](commercial_summary.csv) | Five hardware and associated services, each run in six distinct commercial and qualification scenarios |
| [Programme cash](vehicle_and_research_programme.csv) | Four ten-year research, test and deployment budget cases separating material and operator costs from sponsorship |

The [acceptance scorer](../acceptance.py) uses actual independent, chronological attempts from specified trial cohorts. Mechanical calculations are illustrative and supply no operating limits.
