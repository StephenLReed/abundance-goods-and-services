# E-131 numerical replays

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier or point Python to its absolute script path. It requires the Python standard library plus the portfolio's shared [ten-year contract model](../../../portfolio/contract_model.py).

- [Approved forecast](approved_forecast.csv) replays filed constrained, central and fast endpoints.
- [Release and recoil](release_and_recoil.csv), [clearance and curve](clearance_and_curve.csv) and [imaging](imaging.csv) use transparent nominal physics assumptions. They size test conditions. They carry no approved safety ratings.
- [Commercial markets](commercial_markets.csv), [cash](commercial_cash.csv) and [summary](commercial_summary.csv) replay four independent products across six cases over 2027–2036. Values are constant 2026 dollars. Discounting starts before 2027 and includes initial investment. Working capital follows receipts. Price and cost multipliers are case assumptions rather than inflation.
- [Funded host programme](funded_host_programme.csv) gives costs, assumed funding, access and match targets by year in five plans. It models an incremental allocation from E-128 access already financed and approved. Zero matches in an earlier year indicates the booked deployment gate has not been allocated by the modeled programme.
- [Offer assumptions](../offers.csv) and [host programme assumptions](../programme_assumptions.csv) are editable. [Acceptance replay](../acceptance.py) operates on observed results independent of modeled uptake.
