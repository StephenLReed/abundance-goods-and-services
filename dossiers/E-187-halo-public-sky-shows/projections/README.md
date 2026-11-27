# Replays

Run `python acceptance.py` for synthetic positive and failure checks, then `python model.py` from the dossier directory to rebuild all CSV files. Only standard library and the portfolio account model are required.

| CSV | Content |
|---|---|
| `adoption.csv`, `adoption_2036.csv` | Annual industry program trajectories and an independent target-year record replay for four potential delivery classes |
| `approved_forecast.csv` | Unmodified original scenario probabilities, as fractions, separate from conditional proof inputs |
| `commercial_cash.csv`, `commercial_2036.csv`, `commercial_year_10.csv`, `market.csv` | Independent ten-year contract paths from first opening, discounted cash, working capital, differences in sales and staffing, and addressable budget |
| `ground_proof_funding.csv` | Independent ground research budgets under external readiness, late readiness and understated support |
| `observer_geometry.csv`, `recognition.csv`, `weather.csv` | Observer scales and original-panel and weather sensitivities |

Source financial assumptions live in `offers.csv` and conditional adoption inputs in `cases.csv`. Figures model proposals and contain synthetic cases.
