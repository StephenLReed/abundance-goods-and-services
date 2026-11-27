"""Replay verified assignment versus remote priority, workload and economics."""

from csv import DictReader
from math import sqrt
from pathlib import Path
from statistics import NormalDist
import sys

from acceptance import Audience, Desk, Quality, qualifies

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as file:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(file)]


def fixture(p):
    desks = tuple(Desk(f"independent-{i}", "alpha" if i < 2 else "beta", 40,
                       int(p["high_field_count"]) - (i % 2), int(p["routine_field_count"]),
                       int(p["high_remote_count"]) - (i % 2), int(p["routine_remote_count"]), True)
                  for i in range(3))
    trial = Audience((480, 480, 480), True, p["field_cue_gain"], p["field_lower"], p["explicit_cue_gain"], p["explicit_lower"])
    evidence = (Quality(102, 300, int(p["field_fact_count"]), int(p["unresolved_field_error"]), True),
                Quality(108, 300, int(p["remote_fact_count"]), 0, True))
    return desks, trial, evidence


def proof(cases):
    for p in cases:
        desks, trial, evidence = fixture(p)
        field = qualifies(desks, True, trial, evidence)
        ordered_remote = not field and qualifies(desks, True, trial, evidence, field=False)
        routine_rate = sum(d.routine_field_reports for d in desks) / sum(d.original_pairs for d in desks)
        yield dict(case=p["case"], independently_verified_field_signal=field,
                   independently_verified_ordered_remote=ordered_remote,
                   at_least_15pt_routine_drop=field and bool(p["baseline_matched_and_independent"])
                   and p["baseline_routine_field_rate"] - routine_rate >= .15,
                   at_least_quarter_routine_automation_displacement=field and p["routine_automated_substitutions"] >= 10,
                   eligible_us_desks=int(p["eligible_desks"]), modeled_us_field_signal_desks=int(p["field_signal_desks"]),
                   modeled_us_remote_priority_desks=int(p["remote_priority_desks"]))


def workload():
    for field_fraction in (0, .35, .60, 1):
        field, remote = 100 * field_fraction, 100 * (1 - field_fraction)
        for mode, field_operator_hours in (("staffed", 5), ("qualified_equipment", 4.1)):
            yield dict(events=100, field_events=round(field), labor_mode=mode,
                       total_labor_hours=round(field * field_operator_hours + remote * 2, 1),
                       loaded_hourly_rate=58, estimated_direct_labor=round(58 * (field * field_operator_hours + remote * 2)))


def response():
    for n in (400, 480, 800, 1200):
        normal = NormalDist()
        for weighting_design in (1, 1.3):
            se = sqrt((.25 + .6 * .4) * weighting_design / n)
            yield dict(per_arm=n, design_effect=weighting_design, observed_gain=.10,
                       two_contrast_simultaneous_lower=round(.10 - normal.inv_cdf(.9875) * se, 5))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases)))
    write_rows(out / "direct_workload.csv", list(workload()))
    write_rows(out / "audience_uncertainty.csv", list(response()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
