# E-107 · Colocated power margins

| Field | Value |
|---|---|
| Status | Design complete |
| Dossier tier | B |
| Source dossier | `dossiers/E-107-vance-field-colocated-power-margin.md` |
| Source SHA-256 | `9f771952ce645005c72bf2a257d704ec88e7caaf090fafedc8b021f2d8dffb72` |

See the [portfolio index](../../portfolio/index.md) for source provenance and progress.

The design compares firm colocation, flexible hybrid operation and export-oriented generation. It replays dated market prices and weather, traces battery energy to source, and compares identical solar assets across sale configurations.

- [Design and embodiments](design.md)
- [Business plan](business-plan.md)
- [Dependencies](dependencies.md)
- [Consullo acceptance objectives](objectives.md)
- [Evidence and assumptions](evidence.md)
- [Replay model](model.py), [assumptions](assumptions.json), [summary](projections/summary.md), [annual cash](projections/annual.csv) and [trace checks](projections/trace_checks.csv)

Run `PYTHONDONTWRITEBYTECODE=1 python3 model.py --source /home/reed/docs/designs/technical-reports/empire-of-abundance` from this directory. The source location defaults to that same technical-report path.
