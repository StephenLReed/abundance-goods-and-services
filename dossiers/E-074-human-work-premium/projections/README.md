# E-074 · Replays

Run **python -B model.py** from this folder's parent with Python 3.10 or later. The model uses only synthetic paired offers, generated trial arms and scenario cash assumptions. Currency is constant 2026 U.S. dollars. Assumed orders and prices vary by scenario.

| File | Contents |
|---|---|
| [market_outcomes.csv](market_outcomes.csv) | Eight scenario verdicts, retaining evidence for narrower markets when broad price remains unresolved. |
| [class_results.csv](class_results.csv) | Market-level gates and audit counts, transaction-volume-weighted and equal-platform ratios, pair bootstrap bounds, separate bundle and free comparator results. |
| [comparable_offer_pairs.csv](comparable_offer_pairs.csv) | Synthetic audit units, counts, all-in prices, supplier groups and coverage flags. A blank ratio denotes no positive comparator price. |
| [prestige_experiments.csv](prestige_experiments.csv) | Separate simulated prespecified two-arm tests by class at equal price and quality, with effect and 95% interval. |
| [market_size.csv](market_size.csv) | Gross market and fee estimates by offer class. |
| [business_annual.csv](business_annual.csv) · [business_summary.csv](business_summary.csv) | Five revenue, costs, cash and return scenarios, each over 2032–41 with separate startup outlay, working capital and transaction pass-through. Audit-only shocks have no modeled change to vendor sales. |
| [embodiment_economics.csv](embodiment_economics.csv) | Orders or billed organization years, gross value, revenue and direct cash contribution for each of the four embodiments across each operating year and business case. |

The pair bootstrap draws within each synthetic supplier group and therefore conditions on the observed group set. Actual inference requires independently verified frames and sensitivity to provider-level dependence. Study comparisons are scored on the October 2035–September 2036 window. The business projection uses calendar years and its 2036 company orders carry no market-wide audit weight.
