"""Replay housing compatibility, verified offer clocks and separate funding flows."""

from csv import DictReader
from datetime import date, timedelta
from math import ceil
from pathlib import Path
import sys

from acceptance import Offer, Region, timely_share, verdict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP = (.035, .081, .15, .244, .354, .503, .667, .824, 1, 1.045)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "region", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def proof(cases, data):
    regions = [Region(row["region"], int(row["weight"]), row["high_reach"] - row["width"],
                      min(1, row["high_reach"] + row["width"]), True) for row in data]
    population = sum(r.weight for r in regions)
    national = sum(row["weight"] * row["high_reach"] for row in data) / population
    lower = sum(r.weight * r.annual_continuous_lower for r in regions) / population
    for p in cases:
        high = p["case"] == "high"
        rows = []
        for i in range(100):
            start = date(2036, 7, 1) + timedelta(days=i % 7)
            lateness = 21 if i < p["first_30_completed"] else 62 if i < p["days_90_completed"] else 102
            rows.append(Offer(str(i), start, f"leased-{i}", start + timedelta(days=lateness - 1),
                              start + timedelta(days=lateness), 365, True, True, True))
        primary = verdict(regions, high)
        yield dict(case=p["case"], resident_frame=population, national_continuous_point=round(national, 6) if high else "",
                   national_continuous_lower=round(lower, 6) if high else "",
                   main=primary, national_95=verdict(regions, high, national=.95),
                   every_territory_50=verdict(regions, high, territory_floor=True),
                   first_90_day_supported_offers=timely_share(rows, 90),
                   first_30_day_supported_offers=timely_share(rows, 30),
                   expedited_branch=primary == "qualifies" and timely_share(rows, 30) >= .90)


def partition():
    for local_surge in (1, 1.25, 1.5):
        classes = {"standard": (300, ceil(200 * local_surge)), "accessible_specific": (50, ceil(150 * local_surge))}
        for moved_compatible in (0, 25):
            reallocated = min(moved_compatible, max(0, classes["standard"][0] - classes["standard"][1]))
            available = (classes["standard"][0] - reallocated, classes["accessible_specific"][0] + reallocated)
            short = sum(max(0, demand - stock) for stock, (_, demand) in zip(available, classes.values()))
            total = sum(demand for _, demand in classes.values())
            yield dict(request_surge=local_surge, verified_conversions=reallocated, original_requests=total,
                       nominal_available_units=sum(available), max_compatible_matched=total-short)


def funded(cases, *, delay=False, stress=False):
    for p in cases:
        prev_owned = prev_ready = 0
        signed_total = signed_pv = 0
        for year, stage in enumerate(RAMP, 2028):
            homes = min(135_000_000, round(p["reachable_households"] * stage))
            occupied = round(homes * min(1, p["occupancy_fraction"] * (1.5 if stress else 1)))
            ready = occupied + ceil(occupied * p["ready_reserve"])
            owned = round(ready * p["planned_owned_share"])
            leased = ready - owned
            needed = max(0, owned - round(prev_owned * .989))
            tech_available = p["case"] == "high" and year >= 2033 + 4 * delay
            owned_price = p["unit_build_cost"] + (0 if tech_available else p["marginal_delay_cost"])
            capex = needed * owned_price * (1.16 if stress else 1)
            rent = leased * 12 * p["monthly_leased_cost"] * (1.19 if stress else 1)
            run = owned * 12 * (p["monthly_owned_opex"] + (65 if p["case"] == "high" and not tech_available else 0))
            access = occupied * p["annual_turnover"] * 985 + ready * 118
            cost = rent + run + access + capex
            overlap = p["same_program_offset"] * stage * (.65 if stress else 1)
            funding = p["funding_2036"] * stage * (.9 if stress else 1)
            gap = cost - overlap - funding
            signed_total += gap
            signed_pv += gap / 1.045 ** (year - 2027)
            opening_shortfall = max(0, ready - prev_ready)
            prev_owned, prev_ready = owned, ready
            yield dict(case=p["case"], year=year, physical_delay=delay, demand_and_funding_stress=stress,
                       household_reach_frame=homes, occupied_supported_units=occupied, verified_ready_unit_capacity=ready,
                       contract_leased_capacity=leased, ready_owned_stock=owned, new_and_replacement_owned=needed,
                       extra_ready_units_needed_for_opening=opening_shortfall,
                       annual_turnover_placements=round(occupied * p["annual_turnover"]), build_real_cost_per_unit=owned_price,
                       lease_and_utility_cash=round(rent), owned_maintenance_and_service=round(run), transfer_and_inspection=round(access),
                       capital=round(capex), gross_annual_cost=round(cost), reconciled_overlap_hypothesis=round(overlap),
                       modeled_new_funding=round(funding), signed_gap=round(gap), cumulative_gap=round(signed_total),
                       pv_signed_gap=round(signed_pv))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases, load("regions.csv"))))
    write_rows(out / "compatibility.csv", list(partition()))
    write_rows(out / "public_annual.csv", list(funded(cases)) + list(funded([cases[-1]], delay=True))
               + list(funded([cases[-1]], delay=True, stress=True)))
    replay_annual_service_offers(load("offers.csv"), cases, out)
