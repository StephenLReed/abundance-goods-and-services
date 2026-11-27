# Replay

Run `python -B model.py`. Read [provider/quarter planning scopes](adoption_2036.csv), [ten-year direct and adjacent finances](annual_cash.csv), [constant-dollar markets](markets.csv), [engineering transfer grid](transfer_grid.csv) and [approved probabilities](approved_forecast.csv). Edit [sector](../horizon.csv) and [per-offer](../offers.csv) assumptions separately.

The household and job targets are planning estimates. Test-provider count deduplication and the 4% reach haircut illustrate sensitivity without replacing independent representative bounds. `acceptance.score` requires independently frozen original cohorts and applies the original offer, job, scope, household, timing and evidence gates. The paired studies and lifecycle tests are separate signed measurements. The standalone owner cash model uses the same ten-year timeline across alternative offers and separate export prices.
