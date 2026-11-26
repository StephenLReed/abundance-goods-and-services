# E-300 · model summary

Run `PYTHONDONTWRITEBYTECODE=1 python model.py` here to regenerate the CSVs. The files use E-133's depicted U.S. cohort and second-unit trajectory and include no live robot observations.

| Variant fixture | Filled cup | Ripe produce | Utensil | Small turn | Pooled task-family gates |
|---|---:|---:|---:|---:|---:|
| Broad central | 96.8% | 93.8% | 94.2% | 86.8% | 3 of 4 |
| Broad depicted | 94.6% | 94.4% | 95.0% | 95.8% | 4 of 4 |
| Slender central | 94.0% | 88.6% | 95.0% | 92.0% | 3 of 4 |
| Five-digit central | 94.2% | 94.0% | 95.0% | 93.2% | 4 of 4 as an alternate |
| Prepared-set central | 96.8% | 95.4% | 93.8% | 95.0% | 4 of 4 as an alternate |

The table gives point success in the synthetic trials. Gate counts also test the time ratio and a stricter adjusted paired lower confidence limit. The broad central fixture misses the small-turn point and adjusted margin gates, and the slender central fixture misses point and time on produce. Simulated palm/fingertip strata and observed success medians can be replayed separately. There is no implication of physical readiness. [Trial fixture](synthetic_trials.csv) · [Paired comparator](synthetic_comparator.csv) · [Sample sizing](sample_sizing.csv)

The matched automated cost comparison at 20m cumulative units gives $89.05, $111.02, $226.26 and $78.19 direct cost including delivery reserve. Finger-width proxy cutoffs and load/pressure sensitivity capture different mechanical choices. [Cost comparison](matched_volume.csv) · [Contact sensitivity](contact.csv) · [Clearance sensitivity](clearance.csv)

Central ten-year NPV is −$10.19m broad, −$14.66m slender, −$32.55m five digits and +$5.05m prepared tools. The depicted broad business needs 11.28m manufacturing starts, including 9.21m added starts, in 2036 to reach the assumed seller share and export/second-module commitments against the 90.29m household U.S. target. [Annual replay](annual.csv) · [Business plan](../business-plan.md)
