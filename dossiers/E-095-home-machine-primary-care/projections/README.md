# E-095 · Projection replays

Run the replay from the repository root.

```bash
python3 -B dossiers/E-095-home-machine-primary-care/model.py
```

- [Prospective clinical evidence](clinical.csv) and [episode receipts](encounter_fixtures.csv) show synthetic comparisons, permission, activity, handoff and initial-care roles. They exercise the predeclared margins and counterexamples using independent-equivalent inputs, with a variance expansion factor. No fixture emits clinical instructions or makes a live decision.
- [Worlds](worlds.csv), [path-level cost and completed use](path_cost.csv) and [household regional allocations](household_divisions.csv) model original household starts, observed qualifying scope, weighted cost and alternatives. The analytic union uses disjoint start bundles and conditional completion probabilities within access strata. A second start represents another clinical episode and immediate rework costs remain in the originating episode ledger. Synthetic geography is tracking capacity by planned divisions.
- [Operating cash](cash_annual.csv) and [summary](cash_summary.csv) show nine program conditions with paid volume, owned kit cohort purchases and retirement, clinician hours, prelaunch and ten operating years. The financial provider scope and revenue include separate allocated payments and field costs. The offer and type mix in each region remain conditional hypotheses.
- [Vendor cash](service_annual.csv) and [summary](service_summary.csv) use the [portfolio contract cash model](../../../portfolio/contract_model.py) at 12% real discount for a separate integration and assurance supplier. Independent national care adoption has a different denominator.

All clinical and reach outputs are simulation inputs and replays, with external evidence and observed limits cited in [Evidence](../evidence.md). Model years and household counts need to be replaced with witnessed evidence for actual deployment.
