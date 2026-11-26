# E-033 replay

From the dossier directory use Python 3.10 or later.

    PYTHONDONTWRITEBYTECODE=1 python model.py

The standard-library model reads the carried Census aggregate and uses the portfolio cohort cash helper. Its field, policy and resident data are synthetic. The policy is a sequential demonstration with trusted synthetic inputs. Actual deployments need independent authentication, production concurrency, physical safety, site rights and verified human participation.

| Files | What they reproduce |
|---|---|
| [Original homes](original_homes.csv), [Field events](event_examples.csv), [Class rates](classification_rates.csv), [Qualification](qualification.csv) | Two independent operating groups, genuine source-class denominators, matched voting forms and same-household participation. |
| [Policy examples](policy_examples.csv), [Controlled checks](site_challenges.csv), [Requalification](full_period_requalification.csv) | Durable veto and separate membership scopes, limited guest rights, actual timeout, unauthenticated operations, host scope ending and independent recovery. |
| [National results](national_gate.csv), [Household panel](national_original_examples.csv), [Tenure screens](national_tenure_screen.csv) | Probability recontact and random verification from reporters and nonreporters, original eligibility and conservative bounds. |
| [Projection](national_adoption.csv), [High backcast](adoption_high_backcast.csv), [Timing and matching sensitivity](membership_frequency_and_usage.csv), [Vote timing](consent_sizing.csv), [Field recruitment](field_enrolment_sensitivity.csv) | Installed versus core same-home use, independent conditional gates and true approval friction. |
| [Paid markets](markets.csv), [Summary](operating_case_summary.csv), [Annual cash](annual.csv), [Admitted capacity](admissions.csv) | Five distinct paid alternatives and five financial cases with varied cost, price, support, order volume and robotics delays. |
| [Funded cohorts](public_annual.csv), [Public scenarios](public_summary.csv), [Study budget](independent_audit_budget.csv), [Sample sizing](survey_planning.csv), [Source forecast](source_event_forecasts.csv) | Public support on distinct original households, paid evidence work and preserved original milestone forecasts. |

## Reproduce the one observed input

Download the official 2024 ACS 1-year U.S. CSV person and housing files. The raw files are large and remain outside this repository. Run this command with absolute paths to the downloads.

    PYTHONDONTWRITEBYTECODE=1 python pums_anchor.py /path/to/csv_pus.zip /path/to/csv_hus.zip

Use the U.S. files, which exclude the separately published Puerto Rico files. The downloaded archives used here have SHA-256 hashes below. The output is [census_pums_2024.csv](census_pums_2024.csv).

| Archive | SHA-256 |
|---|---|
| csv_pus.zip | afdc6d90c6e2f0bab365ed32d95ba4c4d8ac651162f46ac7861295b2dc469894 |
| csv_hus.zip | 8281008e53de98f0ef81e7a2ee5a8725991dda1ecfd2713ead73246425e515d0 |

The Census aggregate uses one housing weight per occupied unit, with adult count joined from AGEP and 80 housing replicate weights for the share. [Official PUMS downloads](https://www.census.gov/programs-surveys/acs/microdata/access/2024.html), [Official instructions](https://www2.census.gov/programs-surveys/acs/tech_docs/pums/2024ACS_PUMS_User_Guide.pdf)
