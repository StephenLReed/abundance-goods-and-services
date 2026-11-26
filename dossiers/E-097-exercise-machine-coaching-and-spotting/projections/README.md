# Reproduce E-097

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from the dossier directory with the Python standard library. [Dossier model](../model.py), [Model inputs](../assumptions.json), [Weekly and mechanical replay](../qualification.py), [Portfolio contract ledger](../../../portfolio/contract_model.py)

| Dataset | Purpose |
|---|---|
| [Weekly qualification](weekly_qualification.csv) and [Survey precision](survey_precision.csv) | Same-adult weekly controls and example probability-sample planning precision |
| [Mechanical bounds](mechanical_bounds.csv) and [Zero failure](zero_failure_bounds.csv) | Ideal constant-gravity energy, support and average stopping force, and statistical exposure bounds |
| [National population](population.csv), [Population groups](population_groups.csv) and [Capacity](capacity.csv) | Conditional joint reach against midyear assets, allocation and use assumptions |
| [Hardware annual](hardware_annual.csv) and [Hardware summary](hardware_summary.csv) | Cash and deployment from 2028 to 2037 plus 2036 adoption and ten-year outcomes |
| [Access annual](access_annual.csv) and [Access summary](access_summary.csv) | Shared-site buyer costs and conditional access funding, separate from manufacturer economics |
| [Coordination annual](coordination_annual.csv) and [Coordination summary](coordination_summary.csv) | Equipment-neutral institutional adoption and revenue |
| [Markets](markets.csv) | Installed market values for hardware and annual contracts for the adjacent service |

The behavioral controls use synthetic canonical booking identifiers. The population scenarios are explicit weighted aggregates, not population records. They constrain target joint use by installed midyear capacity, including dedicated equipment for the independent-load subset. Available shared capacity is usable protected minutes divided by the segment length. Duplicate coached adults can only contribute once to the national total. Supply, occupancy, and lower-repeat cases reduce service according to changed inputs. Four-session shares and distribution of capacity shortages across groups are scenario inputs. The access-barrier group is assigned first and thus separate from the three remaining geographic groups.

Hardware cash charges year-zero setup and block investment, variable cost, fixed operating costs and working capital. Production scale applies to a learnable cost component. Buyer cash has separate equipment, support, staffing, space and commissioning. Domestic sales take priority when production limits bind. Supplier ledger and buyer expenses represent separate views of the same sale. Financial streams are in real 2026 dollars, with a 12% real discount rate and ten operating years. Outputs give conditional operating and cash cases using synthetic demand, contracts and observed-capability assumptions.
