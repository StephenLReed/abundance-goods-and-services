# Reproduce E-019

From the dossier directory run `PYTHONDONTWRITEBYTECODE=1 python model.py`. The replay uses Python's standard library plus the portfolio's common account cash model. [Assumptions](../assumptions.json), [Replay runner](../model.py), [Qualification](../qualification.py), [Account model](../../../portfolio/contract_model.py)

| Dataset | Measures |
|---|---|
| [Regions](regions.csv), [Safety](safety.csv) | Controlled regional coverage, matched removal, posture, clearance, safety and assured scope |
| [Home originals](home_originals.csv), [Home aggregation](homes.csv), [Offer gates](offer_gates.csv) | Paid original series, selected control traces, per-home count, timeliness, direct inspection and independent ownership |
| [Profile checks](profile_checks.csv), [Qualification](qualification.csv), [Worlds](worlds.csv) | Applied preferences and denials, evidence gate, branch independence and ordered comparator |
| [Reach controls](reach_controls.csv), [Household reach](household_reach.csv) | Naturally repeated sessions, occupied household denominator, effective sample and lower-bound condition |
| [Engineering](engineering.csv) | Conditional six-region, field reliability, phantom mass, pre-stop motion and net time calculations |
| [Hardware annual](hardware_annual.csv), [Hardware summary](hardware_summary.csv), [Markets](markets.csv) | Ten operating years per embodiment, physical production, stock, returns, refills, costs and 2036 plus full-horizon summaries |
| [Adjacent annual](adjacent_annual.csv), [Adjacent summary](adjacent_summary.csv) | Independent test and support venture finance |

Synthetic paired outcomes use illustrative variance, sample size and clustering factors. The full 20-original evaluations run for every enrolled home. The file includes all primary trials and selected control-home traces. Explicit unsafe or unresolved scope, weak comparison, altered fixture, lost direct inspections and off-clock setup are tested independently. The survey replay uses a one-sided Wilson lower bound with an assumed effective sample size for planning. The national reach row is conditional on independent product and usage evidence.

The financial model starts at first scheduled deployment and discounts ten years at 12% real in constant 2026 dollars. Discovery-only cases have no revenue. Ready stock uses a pre-final-90 operating-date proxy, with replacement, returns and retained users tracked independently. Projected household demand, product releases and accounts are scenario inputs. Refills and home adoption are kept distinct.
