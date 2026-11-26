# E-156 · model outputs

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` from this dossier. The replay uses the sibling E-133 depicted high data and the portfolio CSV writer.

| Specialist workload | Median wait | Done within 24h |
|---|---:|---:|
| 30-minute jobs, one lane, 3-hour downstream dispatch | 5.03 hours | 100% |
| Same jobs and lane, 18-hour downstream dispatch | 5.03 hours | 54.46% |
| One-hour jobs, one lane, 3-hour downstream dispatch | 118.79 hours | 5.71% |
| One-hour jobs, two lanes, 3-hour downstream dispatch | 4.98 hours | 100% |

These are hypothetical queue workloads using recurring bursts centered in the day. Actual device availability, long runs, deadlines, regional constraints and failures need observation. [Workload summary](queue_summary.csv) · [Event replay](queue_events.csv)

The audit fixture gives 1,025 qualifying active accounts with a fully funded 90-day account period and recorded minimum qualifying days. A genuine queue can pass 27/30 for all three tracks, 9/10 on each release and at least five competing-resource waits in each block. Identical completion counts can fail when the delay happens before eligibility. Pricing, compute and field evidence require independent verification. [Cohort](synthetic_cohort.csv) · [Audit](synthetic_scores.csv)

The central ten-year NPVs for tiered, inclusive, metered and staffed programs are **+$1.01m, +$19.14m, +$10.83m and +$0.67m**. The depicted tiered high assumes 80.25m U.S. category-active homes and 26.69m fresh 2036 activations including churn. With contracted capacity the seller reaches 8.03m U.S. plus 4.01m export active and projects 16.62m shared resource-hours that year. [Cash and capacity](annual.csv) · [Business plan](../business-plan.md)
