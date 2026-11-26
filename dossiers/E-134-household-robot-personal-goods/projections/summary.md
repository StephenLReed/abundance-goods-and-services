# E-134 · model outputs

Run `python model.py` in the dossier directory to replay the results. The code imports the repository's CSV writer and reads the reference E-133 high path under the sibling dossier. The cases assume different scopes of paid use and deployment. All cash is in constant 2026 dollars.

| Case | Core equal strata | Core natural untagged | Organized | Preloaded |
|---|---:|---:|---:|---:|
| Base | 66.11% | 53.49% | 80.71% | 86.65% |
| Central | 77.05% | 67.48% | 88.10% | 89.91% |
| Depicted high | 90.14% | 86.12% | 95.10% | 95.09% |

These are hypothetical conditional success rates from sequential stages. They exclude any inference about supplier independence, safety clearance, which tasks users request and binary probability of passing the 2036 source test. A mixed-cohort [arithmetic fixture](synthetic_audit.csv) has one passing and one failing supplier despite pooled threshold passage. [Service model](service.csv) · [Scheduled trial fixture](synthetic_trials.csv)

At a 5% prevalence of eligible need, 70% recall and 90% precision imply a false-trigger probability no greater than 0.4094%. Even with zero false triggers, approximately 731 independent negative windows are needed for a 95% one-sided bound at that rate. Clustering and variation across housing and cue types call for a separate actual audit design. [Cue sensitivity](cue_precision.csv) · [Home precision](audit_precision.csv)

Core and alternatives reach 171,950, 260,400 and 180,000 modeled national active U.S. homes in 2036 centrally. The business simulations capture a fraction of these channels. Three ordinary scenarios have 2036 total seller revenue of $1.41m, $4.85m and $14.96m. The central ten-year cash NPV is −$7.58m, +$4.01m and +$9.21m respectively. [Ten-year replay](annual.csv) · [Price and buyer assumptions](buyer_value.csv)

The depicted full-retrieval target of 70.22m U.S. households implies 25.54m new activations in 2036. Without buying extra capacity, the illustrative provider misses 2.55m of its 5.62m U.S. active target. On the funded trajectory, that provider reaches the target and needs to contract 1.13m additional global slots in 2036. The [business plan](../business-plan.md) gives the high case price, budget and distribution conditions. [Capacity replay](depicted_capacity.csv)
