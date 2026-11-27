"""Replay resident opportunities, fleet and site capacity, and funded service."""

from csv import DictReader
from itertools import product
from math import ceil
from pathlib import Path
import sys

from acceptance import Area, nationwide

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP = (.015, .035, .066, .11, .18, .30, .47, .69, 1, 1.08)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "geography", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def reach(p, areas):
    return (round(sum(r["original_citizens"] * r["high_reach"] for r in areas)) if p["funded_universal_legal"]
            else int(p["zero_fare_or_subsidized_local_reach"]))


def areas_with_proof(areas, timing=False):
    for row in areas:
        center = row["high_reach"] - (row["clock_failure"] if timing else 0)
        yield Area(row["geography"], int(row["original_citizens"]), center - row["width"],
                   min(1, center + row["width"]), True)


def proof(cases, regions):
    areas = list(areas_with_proof(regions))
    clock = list(areas_with_proof(regions, timing=True))
    population = sum(r.original_weight for r in areas)
    for p in cases:
        legal = bool(p["funded_universal_legal"])
        threshold = nationwide(areas, legal)
        yield dict(case=p["case"], main_national=threshold, national_with_clocks=nationwide(clock, legal),
                   national_95=nationwide(areas, legal, national_min=.95),
                   every_territory_half=nationwide(areas, legal, territorial_min=.50),
                   pilotless_90pct_main_cohort=threshold == "qualifies" and p["capable_pilotless_pct"] >= .90,
                   powered_lift_90pct_main_cohort=threshold == "qualifies" and p["capable_powered_lift_pct"] >= .90,
                   all_required_feeders_free=threshold == "qualifies" and p["capable_free_feeder_pct"] == 1,
                   realized_round_trips_10pct=threshold == "qualifies" and p["exercise"] >= .10,
                   modeled_air_access_residents=reach(p, regions),
                   bounded_air_1pct_two_markets=bool(p["resident_free_air"]) and reach(p, regions) >= .01 * population
                   and p["qualified_no_fare_market_count"] >= 2 and threshold != "qualifies")


def aircraft(legs, seats, weather=.85, technical=.92, occupied=.78, fill=.64, slots=8):
    departures = legs / (occupied * fill * seats)
    installed = ceil(departures / (300 * slots * weather * technical))
    movement_channels = ceil(2 * departures / 300 / (8 * 12 * .70))
    return departures, installed, movement_channels


def throughput():
    for people, exercise, seats, loading in product((264_000_000, 310_700_000), (.01,.05,.10,.25), (4, 8, 12), (.64,.78)):
        legs = round(24 * people * exercise)
        departures, fleet, channels = aircraft(legs, seats, fill=loading)
        yield dict(reached=people, exercise=exercise, seats=seats, occupied_load=loading, passenger_legs=legs,
                   annual_aircraft_departures=round(departures), installed_aircraft=fleet, movement_channels=channels,
                   gross_stage_at_249=legs * 249, full_fee_operator_363=legs * 363)


def publicly_funded(cases, regions, *, delay=False, stress=False):
    for p in cases:
        high = p["case"] == "high"
        signed = discounted = 0
        for yr, stage in enumerate(RAMP, 2028):
            residents = min(330_000_000, round(reach(p, regions) * stage))
            usage = p["exercise"] * (1.5 if stress else 1)
            legs = round(residents * 24 * usage)
            price = p["route_stage_cost"]
            if high and yr < 2034 + 3 * delay:
                price += 34
            if stress:
                price *= 1.20
            flights, fleet, channels = aircraft(legs, 4, weather=.75 if stress else .85, fill=.54 if stress else .64)
            stage_contract = legs * price
            feeder_and_recovery = legs * p["feeder_and_recovery_cost"]
            standby = residents * p["annual_availability_per_practical_resident"]
            administration = .035 * (stage_contract + feeder_and_recovery + standby)
            cash = stage_contract + feeder_and_recovery + standby + administration
            surface_reach = round(p["surface_reach"] * stage)
            surface_trips = round(surface_reach * 12 * p["surface_exercise"])
            surface_cost = surface_trips * 24 + surface_reach * 9
            assumed_funding = p["stage_funding_2036"] * stage * (.88 if stress else 1)
            gap = cash - assumed_funding
            signed += gap
            discounted += gap / 1.04**(yr - 2027)
            yield dict(case=p["case"], year=yr, delayed_physical=delay, combined_stress=stress,
                       actual_or_subsidized_catchment_residents=residents, completed_round_trips=legs // 2,
                       passenger_legs=legs, actual_departures=round(flights), installed_aircraft=fleet, station_channels=channels,
                       stage_price=round(price, 2), stage_contract=round(stage_contract), feeder_and_recovery=round(feeder_and_recovery),
                       explicit_standby=round(standby), administration=round(administration), total_air_cost=round(cash),
                       funding_hypothesis=round(assumed_funding), signed_gap=round(gap), cumulative_signed_gap=round(signed),
                       pv_signed_gap=round(discounted), separate_surface_reach=surface_reach, separate_surface_returns=surface_trips,
                       separate_surface_funded_cost=surface_cost, illustrative_operator_aircraft_stock_capital=fleet * 2_400_000,
                       illustrative_operator_station_channel_stock_capital=channels * 2_900_000)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases, regions = load("cases.csv"), load("regions.csv")
    write_rows(out / "qualification.csv", list(proof(cases, regions)))
    write_rows(out / "capacity.csv", list(throughput()))
    fiscal = list(publicly_funded(cases, regions)) + list(publicly_funded([cases[-1]], regions, delay=True))
    fiscal += list(publicly_funded([cases[-1]], regions, delay=True, stress=True))
    write_rows(out / "public_annual.csv", fiscal)
    replay_annual_service_offers(load("offers.csv"), cases, out)
