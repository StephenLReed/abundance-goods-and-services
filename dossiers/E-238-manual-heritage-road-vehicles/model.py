"""Replay local coexistence, heritage miles and operator cash."""

from csv import DictReader
from datetime import date
from pathlib import Path
import sys

from acceptance import MONTHS, Ride, VehicleDay, qualifies

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

FHWA_2024_LIGHT_DUTY_MILES = 2_924_107_000_000


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def scenarios(cases):
    for p in cases:
        rides = tuple(Ride(f"{y}-{m}-{i}", "A", date(y, m, 1 + i % 28), True, True, True, True)
                      for y, m in sorted(MONTHS) for i in range(int(p["shared_launch_metro_rides_month"])))
        heritage = tuple(VehicleDay(str(i), str(i % 9), "A", date(2036, 6, day),
                                   1978 if i == 0 and p["fixture_1978_pickup"] else 1965, i == 0, True, True)
                         for i in range(int(p["fixture_originals"])) for day in range(1, 1 + int(p["days_per_original"])))
        miles = p["active_50_year_originals"] * p["miles_per_original"]
        yield dict(case=p["case"], ordinary_public_coexistence=qualifies(rides, heritage, "A"),
                   repeated_1978_pickup=qualifies(rides, heritage, "A", pickup=True),
                   modeled_coexistence_metros=int(p["overlap_metros"]),
                   modeled_active_original_us_vehicles=int(p["active_50_year_originals"]),
                   heritage_miles=round(miles), heritage_pct_fhwa_2024_light_duty_miles=round(miles / FHWA_2024_LIGHT_DUTY_MILES * 100, 6),
                   launch_metro_annual_completed_paid_rides=len(rides))


if __name__ == "__main__":
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(output / "coexistence.csv", list(scenarios(cases)))
    replay_annual_service_offers(load("offers.csv"), cases, output)
