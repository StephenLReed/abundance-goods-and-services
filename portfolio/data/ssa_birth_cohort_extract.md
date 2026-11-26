# SSA cohort mortality extract

The extract contains the 1976 and 1986 birth cohorts at ages 50–119, with male and female columns kept in long form. It uses the public SSA detailed 2024 Trustees intermediate projection and detailed 2026 Trustees assumptions I, II and III. This is a local subset of the technical report's frozen public source archive.

For each source file in [the provenance manifest](ssa_birth_cohort_provenance.csv), select birth cohorts 1976 and 1986 and ages 50–119. Retain the third field of the original rows as annual death probability and the eighth as published expectation of remaining life. For 2026 the frozen JSON organizes identical rows by birth year under the rows field. Ages after 119 are outside the published extract. The model's explicit tail extensions have no official SSA status. Whole-population comparisons also need the different Social Security area and U.S. resident scope documented.

[SSA current cohort files](https://www.ssa.gov/OACT/Downloadables/CY/index.html) · [2024 vintage](https://www.ssa.gov/OACT/HistEst/CohLifeTables/2024/CohLifeTables2024.html) · [Public source archive used by the technical report](/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/life-to-130)
