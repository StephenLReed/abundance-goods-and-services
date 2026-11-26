# E-064 replay outputs

From the dossier directory run `PYTHONDONTWRITEBYTECODE=1 python model.py`. The model uses the Python standard library and the shared portfolio contract model.

- [Settlement fixture](settlement_fixture.csv) tracks distinct original person-months, posting cutoff, partials and availability. It uses synthetic cents.
- [Original monthly coverage](monthly_channel_coverage.csv) and [operating gates](monthly_path_minima.csv) show 11 rollout cases over 12 original months and five exclusive delivery strata.
- [Amount sensitivities](standard_amounts.csv) compare the ordinary annual cost of the original $25/$100/$500/$1,000 thresholds and the $250 depicted-plan sizing. [CPI examples](cpi_fixture.csv) use fictional monthly price indices to demonstrate the real amount cutoff.
- [Annual public cash](public_annual.csv) and [public case summary](public_summary.csv) model nine embodiments or sensitivities, preparation and launch in 2032–35 and a full 2036–45 horizon. Annual finances are in constant 2026 dollars.
- [Annual vendor plan](vendor_annual.csv) and [vendor summary](vendor_summary.csv) model adjacent buyers separately from beneficiary payment.

All recipient cases are illustrative. Legal and proportion tests must use observed original eligibility and actual monthly amounts to determine the original outcome.
