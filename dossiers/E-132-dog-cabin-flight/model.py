"""Cost three independent offers and five animal care programmes over ten years."""

from csv import DictReader
from dataclasses import dataclass
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

START, TARGET = 2027, 2036
TERM = {"first_year": START, "operating_years": 10, "discount_rate": .12,
        "working_capital_fraction_of_revenue": .09}


@dataclass(frozen=True)
class Case:
    name: str
    branch: str
    new_account_multiplier: float
    price_multiplier: float
    cost_multiplier: float
    churn: float
    authorized_robot_year: int
    delay: int = 0


CASES = (
    Case("base", "base", 1, .94, 1.08, .16, 2045),
    Case("central", "central", 1, 1, 1, .11, 2035),
    Case("series_high", "high", 1, 1, .96, .08, 2033),
    Case("central_slower_paid_referrals", "central", .68, .90, 1.15, .16, 2044, 2),
    Case("central_delayed_physical_automation", "central", 1, 1, 1.035, .11, 2044),
    Case("series_high_delayed_physical_automation", "high", 1, 1, 1.025, .08, 2044),
)


def load(path):
    with (HERE / path).open(newline="") as stream:
        for row in DictReader(stream):
            yield {key: parse(key, value) for key, value in row.items()}


def parse(key, value):
    if key in {"offer", "unit", "case"}:
        return value
    if key in {"base_us", "central_us", "high_us"}:
        return [int(n) for n in value.split("|")]
    return float(value) if "." in value else int(value)


def limit_schedules(offer, case):
    planned = {**offer, "central_us_new": offer[f"{case.branch}_us"]}
    us, exports = plan_account_sales(planned, vars(case), TERM["operating_years"])
    if case.delay:
        us = ([0]*case.delay + us)[:TERM["operating_years"]]
        exports = ([0]*case.delay + exports)[:TERM["operating_years"]]
    for index, (u, x) in enumerate(zip(us, exports)):
        robot = START + index >= case.authorized_robot_year
        capacity = offer["manual_deliveries"] + robot * offer["qualified_robot_extra"]
        if not robot:
            fraction = 1 - offer["robot_dependent_new_account_fraction"]
            u, x = round(u*fraction), round(x*fraction)
        if u + x > capacity:
            u = min(u, round(capacity * u / (u + x)))
            x = min(x, capacity - u)
        us[index], exports[index] = u, x
    return us, exports


def financials(offer, case):
    us, exports = limit_schedules(offer, case)
    inputs = {**offer, "fixed_opex_annual_growth": .021}
    for row in simulate(TERM, inputs, vars(case), us, exports):
        yield {"offer": offer["offer"], "case": case.name, **row}


def markets(offers):
    for offer in offers:
        us, export = offer["us_sam"], offer["export_sam"]
        fee = offer["annual_us_fee"]
        yield dict(offer=offer["offer"], unit=offer["unit"], eligible_us_accounts=us,
                   eligible_global_accounts=us+export, us_annual_tam=us*fee,
                   global_annual_tam=round(us*fee+export*fee*offer["export_price_fraction"]))


def programme(assumptions):
    for item in assumptions:
        for year in range(START, TARGET+1):
            progress = (year-START) / (TARGET-START)
            final = year == TARGET
            missions = item["companion_missions_2036"] if final else 0
            care = item["earth_care_itineraries_2036"] if final else 0
            dogs = item["dogs_manifested_2036"] if final else 0
            reserved = item["routes_booked_2036"] if final else 0
            patch_clearance = bool(item["patch_gate_cleared"])
            patched = min(item["patched_missions_target_2036"], missions) if patch_clearance else 0
            if not final:
                patched = 0
            sessions = round(item["ground_sessions_target_2036"] * progress)
            notes_and_readiness = 92000 + sessions * 34500
            compartment = (680000 if item["vet_research_started_year"] else 205000) if year == item["fit_year"] else 0
            flight_allocation = reserved*395000 + missions*145000
            veterinary_and_backup = missions*110000 + care*3600
            # The research cost is a contingent financing allowance for a partner, not a quoted clinical programme.
            research = item["vet_research_started_year"] and year >= item["vet_research_started_year"]
            formulation_and_evidence = 420000 if research and (not final or patch_clearance) else 0
            total = notes_and_readiness + compartment + flight_allocation + veterinary_and_backup + formulation_and_evidence
            host = round(total * item["host_share"])
            sponsor = round((total - host) * item["sponsor_share_of_uncovered"])
            yield dict(case=item["case"], year=year, candidate_routes_booked=reserved, distinct_dogs_manifested=dogs,
                       qualifying_companion_missions_target=missions, approved_patch_missions_target=patched,
                       tagged_earth_care_itineraries=care, bench_or_analogue_sessions=sessions, readiness=notes_and_readiness,
                       supported_equipment_and_installation=compartment, incremental_cabin_allocation=flight_allocation,
                       veterinary_and_backup_care=veterinary_and_backup, independent_patch_research=formulation_and_evidence,
                       programme_cost=total, assumed_host_cost_share=host, sponsor_commitments_needed=sponsor,
                       unallocated_funding=total-host-sponsor)


def main():
    offers = list(load("offers.csv"))
    programmes = list(load("programme_assumptions.csv"))
    cash = [row for offer in offers for case in CASES for row in financials(offer, case)]
    archive = {
        "approved_forecast": list(engineering.original_forecast()),
        "mechanics": list(engineering.restraint_and_contact()),
        "welfare_evidence_limits": list(engineering.welfare_evidence_limits()),
        "commercial_markets": list(markets(offers)), "commercial_cash": cash,
        "commercial_summary": [r for r in cash if r["calendar_year"] == TARGET],
        "host_and_veterinary_programme": list(programme(programmes)),
    }
    for name, rows in archive.items():
        write_rows(HERE/"projections"/(name+".csv"), rows)


if __name__ == "__main__":
    main()
