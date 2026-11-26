# E-072 · replay summary

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier. The national examples hold counterfactual U-3 at 4.4% and use the source's illustrative 175m labor force.

| Scenario | 36-month unique direct losses | Average U-3 in the final 24 months | Allowing for exits, final employment |
|---|---:|---:|---:|
| Base, incremental | 0.90m | 4.45% | 167.18m |
| Central, uneven | 3.80m | 4.78% | 166.15m |
| Broad losses, rapid absorption | 7.70m | 4.95% | 165.70m |
| Broad persistent loss | 10.50m | 6.69% | 160.20m |
| Depicted high backsolve | 15.64m | 10.00% | 150.07m |

The modeled high assumes shocks big enough to produce both 10% cumulative gross displacement and 10% sustained U-3. It implies about 0.56m additional search entrants monthly outside the direct loss group. The breadth and attribution metrics require real evidence. [Monthly replay](monthly_labor.csv) · [Upper tail and production scale](extreme_scale.csv) · [Source stress probabilities](extreme_conditional_risk.csv)

The central 2036 work-sharing program serves 125,000 with $250.17m outlay. Reemployment and bridge serves 110,000 at $268.58m. Funded depicted reemployment serves 860,178 at $1.72bn expected outlay. The employer-paid alternative has +$106.07m central ten-year NPV. Exposure, actual enrollment and additional employment effects are separate counts. [Budgets](annual_budget.csv) · [Effect sensitivity](effect_cost_sensitivity.csv)

Four workers qualify in the small identity fixture even though one later loses a principal job after an earlier separate loss and another moves across a Zone boundary. The separate decision fixture leaves a 23-month average unresolved when one missing month can flip the result, and preserves a passing union from gross loss when unemployment attribution is unresolved. [Worker fixture](synthetic_worker_events.csv) · [Decision fixture](synthetic_route_decisions.csv)
