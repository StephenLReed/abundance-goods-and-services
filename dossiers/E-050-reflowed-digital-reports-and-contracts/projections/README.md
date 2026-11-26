# Reproducing the section-native review analysis

Run `python -B model.py` from the dossier directory. Python uses the standard library and the portfolio's shared cohort model. [Assumptions](../assumptions.json) stores estimated market, population and commercial inputs. The field records are synthetic. Operational numbers are 2026 real dollars where amounts are reported.

| Artifact | Interpretation |
|---|---|
| [Cross-version references](section_reference_replay.csv), [Archive verification](archive_verification_replay.csv), [Review classification](reader_mode_replay.csv) | Exact and changed references, proof assumptions for independent retrieval, authorized viewing, accessible reflow and first observed review. |
| [Weighted episode bounds](weighted_episode_bounds.csv), [Adjudication](adjudication.csv), [Original sample examples](original_episode_examples.csv), [Sizing](sampling_sensitivity.csv) | Original professional review units by sector, selection probabilities, separate report and contract gates and missingness. |
| [Source forecast](source_forecast.csv), [Planning frame](professional_frame.csv), [Adoption](adoption.csv) | Source belief replay, stage-wise planning estimates, and assumptions about eligible national scale. |
| [High adoption](high_backcast.csv), [Other providers](high_external_supply.csv), [Partner integration scale](integration_capacity.csv), [Projected room-equivalents](projection_room_capacity.csv) | Original required first reviews and room cases, with provider overlap and other distribution required. |
| [Market terms](market_terms.csv), [Operating cases](economics_summary.csv), [Yearly operating cash](annual_cash.csv) | Five alternative embodiments across base, central, series high, downside and delayed automation. |
| [Study budget](independent_study_budget.csv) | Separate field and national verification costs. |

Actual field and legal validation require independent artifacts and settings documented in [Evidence](../evidence.md).
