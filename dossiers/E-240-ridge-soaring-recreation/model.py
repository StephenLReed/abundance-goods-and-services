"""Replay runway-independent terrain evidence and small site businesses."""

from csv import DictReader
from datetime import date, timedelta
from pathlib import Path
import sys

from acceptance import Departure, qualifies

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as handle:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(handle)]


def evaluate(cases):
    for case in cases:
        days = tuple(day for day, n in enumerate((4, 4, 3, 3, 3, 3)) for _ in range(n))
        rows = tuple(Departure(str(i), date(2036, 4, 1) + timedelta(days=day * 6), str(i % 10),
                               str(i % 2), "wing-A", True, 12 if i < case["clock_pass"] else None,
                               i < case["control_interventions"], True) for i, day in enumerate(days))
        conventional = qualifies(rows, True)
        active = qualifies(rows, True, active=True)
        yield dict(case=case["case"], conventional_fixture=conventional, active_fixture=active,
                   same_caprock_active=active and bool(case["caprock_authorized"]), cleared_sites=int(case["cleared_sites"]),
                   active_sites_after_proof=int(case["active_sites"]) if active else 0,
                   clear_window_departures_low=int(case["cleared_sites"] * case["low_dependable_days"] * case["launches_per_day"]),
                   clear_window_departures_high=int(case["cleared_sites"] * case["high_dependable_days"] * case["launches_per_day"]))


def lift():
    for air in (.4, .75, 1.1):
        yield dict(updraft_metres_sec=air, glider_sink_metres_sec=.75, ten_minute_height_change_m=round((air - .75) * 600),
                   ten_minute_0_1_mps_bias_m=60)


if __name__ == "__main__":
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(output / "qualification_and_adoption.csv", list(evaluate(cases)))
    write_rows(output / "lift.csv", list(lift()))
    replay_annual_service_offers(load("offers.csv"), cases, output)
