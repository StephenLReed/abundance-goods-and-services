"""Replay whole outings, operating block costs, adopted corridors and vendor cash."""

from csv import DictReader
from datetime import date, timedelta
from math import ceil
from pathlib import Path
import sys

from acceptance import Movement, Request, qualifies

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def fixture(p, crewed):
    movements, requests = [], []
    eligible = int(p["eligible_day_of_season"])
    accepted_count = int(p["accepted_day_of_season"])
    itinerary_count = int(p["valid_itinerary_season"])
    for season, season_start in (("winter", date(2036, 1, 6)), ("summer", date(2036, 6, 6))):
        # Forty occupied paid returns per season, each with two separate parties.
        capacity = 80
        for i in range(capacity):
            day = season_start + timedelta(days=i // 2)
            ids = tuple(f"{season}-{i // 2}-{direction}" for direction in ("out", "back"))
            if i % 2 == 0:
                air = p["late_airborne_mins"] if i >= 68 else p["base_airborne_mins"]
                for key, direction in zip(ids, ("out", "back")):
                    movements.append(Movement(key, day, season, direction, True, crewed, not crewed, False,
                                              air, air + p["pad_increment_min"]))
            requests.append(Request(f"{season}-paid-{i}", day, day - timedelta(days=3), season, True, True, True,
                                    *ids, True, 5, 8.5, False))
        for i in range(eligible):
            match = i < itinerary_count
            accepted = i < accepted_count
            dated = season_start + timedelta(days=i % 40)
            ids = tuple(f"{season}-{i % 40}-{direction}" for direction in ("out", "back"))
            requests.append(Request(f"{season}-dayof-{i}", dated, dated, season, True, accepted, match,
                                    *ids, match, 5 if match else 0, 8.5 if match else 0, False))
    return tuple(movements), tuple(requests)


def proof(cases):
    for p in cases:
        piloted_legs, piloted_requests = fixture(p, crewed=True)
        auto_legs, auto_requests = fixture(p, crewed=False)
        automatic = bool(p["auto_authorized"])
        yield dict(case=p["case"], piloted_route_fixture=qualifies(100, piloted_legs, piloted_requests, autonomous=False),
                   automatic_route_fixture=automatic and qualifies(100, auto_legs, auto_requests),
                   automatic_pad_25=automatic and qualifies(100, auto_legs, auto_requests, pad_median=True),
                   one_way_airborne_typical_minutes=p["base_airborne_mins"],
                   one_way_door_to_trail_minutes=sum(p[key] for key in
                       ("base_airborne_mins", "origin_surface_mins", "destination_surface_mins", "waiting_handling_mins")),
                   accepted_day_of_share=round(p["accepted_day_of_season"] / p["eligible_day_of_season"], 3),
                   day_of_itinerary_share=round(p["valid_itinerary_season"] / p["accepted_day_of_season"], 3))


def physics():
    for route_factor, lost in ((1, 0), (1.05, 3), (1.10, 5)):
        yield dict(nominal_km=100, flown_km=round(100 * route_factor), lost_minutes=lost,
                   cruise_ground_speed_kmh=round(100 * route_factor * 60 / (25 - lost), 1))


def operator(cases, delayed_robotics=False, demand_scale=1, cost_scale=1):
    for p in cases:
        for mode in ("surface", "piloted", "autonomous"):
            target = p[f"{mode}_corridors"]
            npv = cumulative = 0
            previous = 0
            unit_capex = {"surface": 85000, "piloted": 925000, "autonomous": 1320000}[mode]
            unit_fixed = {"surface": 34000, "piloted": 210000, "autonomous": 185000}[mode]
            for year, ramp in zip(range(2028, 2038), (.04, .09, .17, .26, .38, .54, .73, .88, 1, 1.1)):
                new = round(target * ramp) if mode != "autonomous" or year >= 2035 else 0
                daily_bookings = p["daily_bookings"] * demand_scale
                bookings = round(new * p["days_year"] * daily_bookings)
                mode_share = {"surface": .27, "piloted": 1, "autonomous": .90}
                fare = p["round_trip_party_fare"] * mode_share[mode]
                average_seats = p["cabin_seats"] * p["load_factor"]
                legs = round(new * p["days_year"] * 2 * ceil(daily_bookings / average_seats))
                leg_cost = {"surface": 63, "piloted": 312, "autonomous": 242}[mode]
                if mode == "autonomous" and year >= 2035 + 3 * delayed_robotics:
                    leg_cost -= 14
                attachment_per_booking = 0 if mode == "surface" else 42
                var = (legs * leg_cost + bookings * attachment_per_booking) * cost_scale
                receipts = bookings * fare
                capex = max(0, new - round(previous * .96)) * unit_capex
                fixed = new * unit_fixed
                cash = receipts - var - fixed - capex
                cumulative += cash
                npv += cash / 1.12**(year - 2027)
                previous = new
                yield dict(case=p["case"], mode=mode, year=year, adopted_corridors=new, paid_round_trip_bookings=bookings,
                           operated_one_way_movements=legs, receipts=round(receipts), variable_cost=round(var),
                           fixed_cost=round(fixed), corridor_capex=round(capex), cash=round(cash),
                           cumulative=round(cumulative), npv=round(npv),
                           break_even_operating_fare=round((var + fixed) / bookings, 2) if bookings else "",
                           delayed_robotics=delayed_robotics, demand_scale=demand_scale, cost_scale=cost_scale)


if __name__ == "__main__":
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(output / "qualification.csv", list(proof(cases)))
    write_rows(output / "speed.csv", list(physics()))
    write_rows(output / "operator_cash.csv", list(operator(cases)))
    stresses = list(operator(cases, delayed_robotics=True, demand_scale=.60, cost_scale=1.22))
    write_rows(output / "operator_downside.csv", stresses)
    replay_annual_service_offers(load("offers.csv"), cases, output)
