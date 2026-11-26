"""Read separate source and series cases and allocate physical overnight capacity."""

from csv import DictReader
from math import ceil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/overnight-sleeper-pods")


def observed(filename):
    with (SOURCE / filename).open(newline="") as table:
        yield from DictReader(table)


def market_cases():
    with (HERE / "scenarios.csv").open(newline="") as table:
        for row in DictReader(table):
            yield {
                key: value if key in {"case", "product"}
                else float(value) if key in {"completion", "paid_fraction_of_operated_inventory"}
                else int(value)
                for key, value in row.items()
            }


def capacity(market):
    rows = []
    for x in market:
        lines = x["through_lines"]
        departures = lines * x["nights_each_way"] * 2 * 52
        raw_berths = departures * x["offered_berths_per_departure"]
        operated = departures * x["completion"]
        paid = int(raw_berths * x["completion"] * x["paid_fraction_of_operated_inventory"])
        active_vehicles = lines * 2
        reserve_vehicles = ceil(active_vehicles * 0.25)
        owned_vehicles = active_vehicles + reserve_vehicles
        receipts = paid * x["fare"]
        vehicle_capital = owned_vehicles * x["vehicle_capital"]
        site_capital = lines * x["station_capital_per_line"]
        comparator = x["comparator_paid_overnight_legs"]
        rows.append({
            **x,
            "scheduled_departures_on_physical_lines": departures,
            "expected_operated_departures": round(operated, 2),
            "offered_berth_departures_once_per_physical_berth": raw_berths,
            "projected_paid_berths_before_pair_allocation": paid,
            "illustrative_share_of_matched_paid_overnight_market": round(paid / comparator, 5) if comparator else "",
            "full_year_gross_ticket_receipts": receipts,
            "regular_circulating_vehicles_or_sleeper_cars": active_vehicles,
            "spares": reserve_vehicles,
            "illustrative_vehicle_or_refit_capital_at_full_rollout": vehicle_capital,
            "illustrative_station_depot_fitout_at_full_rollout": site_capital,
        })
    return rows


def source_probability_rows():
    forecast = SOURCE / "SP00-scenarios-replay.txt"
    for line in forecast.read_text().splitlines():
        if not line:
            continue
        if not line.startswith(" "):
            case = line.lower()
            continue
        title, value = line.strip().rsplit(": ", 1)
        yield {"source_track": case, "endpoint": title, "probability_pct": float(value.strip("%"))}


def matched_capacity_examples(national):
    for x in national:
        case = x["case"]
        line_count = x["through_lines"]
        if line_count == 0:
            continue
        if x["product"] == "private_rail_rooms" and case == "central":
            # Two overlapping Coast Starlight markets draw on a single sixteen-bed pool.
            candidates = (
                ("Sacramento–Klamath Falls", "Coast Starlight", 7, 8),
                ("Davis–Klamath Falls", "Coast Starlight", 7, 8),
                ("Los Angeles–Maricopa", "Sunset Limited", 3, 16),
            )
        else:
            pools = [[] for _ in range(line_count)]
            for pair_index in range(x["distinct_eligible_pairs_assumed"]):
                pools[pair_index % line_count].append(f"candidate pair {pair_index + 1}")
            candidates = []
            for line_index, pairs in enumerate(pools):
                for position, pair in enumerate(pairs):
                    beds, spare = divmod(x["offered_berths_per_departure"], len(pairs))
                    candidates.append((pair, f"slot program {line_index + 1}", x["nights_each_way"],
                                       beds + int(position < spare)))
        for pair, through, nights, beds in candidates:
            paid = int(nights * 2 * 52 * beds * x["completion"] * x["paid_fraction_of_operated_inventory"])
            yield {
                "case": case, "product": x["product"], "candidate_pair": pair,
                "through_departure_pool": through, "nights_each_way": nights,
                "berths_released_on_each_operated_candidate_leg": beds,
                "annual_eligible_paid_berths_at_assumed_rate": paid,
                "eligible_pair_ge_1000_at_assumed_rate": paid >= 1000,
            }
