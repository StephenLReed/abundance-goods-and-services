"""Replay ten calendar years of independently sellable offers and the host programme."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

START, TARGET, YEARS = 2027, 2036, 10
TERM = {"first_year": START, "operating_years": YEARS, "discount_rate": .12,
        "working_capital_fraction_of_revenue": .07}


@dataclass(frozen=True)
class Case:
    name: str
    branch: str
    new_account_multiplier: float
    churn: float
    price_multiplier: float
    cost_multiplier: float
    robotics_ready: int
    order_delay: int = 0


CASES = (
    Case("base", "base", 1, .14, .92, 1.10, 2042),
    Case("central", "central", 1, .10, 1, 1, 2035),
    Case("series_high", "series", 1, .08, 1, .96, 2033),
    Case("central_host_and_buyers_delayed", "central", .68, .15, .91, 1.16, 2043, 2),
    Case("central_delayed_physical_automation", "central", 1, .10, 1, 1.03, 2043),
    Case("series_high_delayed_physical_automation", "series", 1, .08, 1, 1.02, 2043),
)


def load(name):
    with (HERE / name).open(newline="") as stream:
        for row in DictReader(stream):
            yield {key: parse(key, value) for key, value in row.items()}


def parse(key, value):
    if key in {"offer", "commercial_unit", "scenario"}:
        return value
    if key.endswith("_orders"):
        return [int(number) for number in value.split("|")]
    return float(value) if "." in value else int(value)


def sales(offer, case):
    selected = {"central_us_new": offer[f"{case.branch}_us_orders"], **offer}
    us, exports = plan_account_sales(selected, vars(case), YEARS)
    if case.order_delay:
        us = ([0] * case.order_delay + us)[:YEARS]
        exports = ([0] * case.order_delay + exports)[:YEARS]
    for index, (domestic, export) in enumerate(zip(us, exports)):
        robot = START + index >= case.robotics_ready
        capacity = offer["annual_manual_base"] + robot * offer["annual_robot_extra"]
        if not robot:
            fraction = 1 - offer["robot_dependent_new_account_fraction"]
            domestic, export = round(domestic * fraction), round(export * fraction)
        if domestic + export > capacity:
            domestic = min(domestic, round(capacity * domestic / (domestic + export)))
            export = min(export, capacity - domestic)
        us[index], exports[index] = domestic, export
    return us, exports


def financials(offer, case):
    us, exports = sales(offer, case)
    shared = {**offer, "us_sam": offer["us_stock_ceiling"], "export_sam": offer["export_stock_ceiling"],
              "fixed_opex_annual_growth": .022}
    operating = list(simulate(TERM, shared, vars(case), us, exports))
    pv = cumulative = -round(offer["initial_investment"] * case.cost_multiplier)
    peak = -cumulative
    for row in operating:
        year = row["calendar_year"]
        ready = year >= case.robotics_ready
        saved = round(row["account_years"] * offer["annual_account_cost"] * case.cost_multiplier *
                      offer["robotics_reducible_service_cost"] * ready)
        cash = row["cash_flow_before_tax_debt"] + saved
        cumulative += cash
        pv += cash / (1 + TERM["discount_rate"]) ** row["operating_year"]
        peak = max(peak, -cumulative)
        yield {"offer": offer["offer"], "case": case.name, "year": year,
               "active_us": row["us_active_end"], "active_exports": row["non_us_active_end"],
               "new_us": row["new_us_accounts"], "new_exports": row["new_non_us_accounts"],
               "delivery_capacity": offer["annual_manual_base"] + ready * offer["annual_robot_extra"],
               "revenue": row["revenue_us"] + row["revenue_non_us"],
               "operating_spend": row["variable_cash_cost"] - saved + row["fixed_cash_opex"] + row["ongoing_cash_capex"],
               "qualified_automation_savings": saved,
               "working_capital": row["ending_working_capital"],
               "free_cash_before_tax_and_debt": cash, "discounted_npv": round(pv), "peak_cash_need": peak}


def markets(offers):
    for offer in offers:
        us = offer["us_stock_ceiling"]
        glob = us + offer["export_stock_ceiling"]
        fee = offer["annual_us_fee"]
        yield {"offer": offer["offer"], "unit": offer["commercial_unit"], "us_eligible_stock": us,
               "world_eligible_stock": glob, "us_annual_tam_at_full_penetration": us * fee,
               "global_annual_tam_at_modeled_prices": round(us * fee + (glob-us) * fee * offer["export_price_fraction"])}


def programmes(assumptions):
    for x in assumptions:
        for year in range(START, TARGET + 1):
            readiness = min(1, max(0, (year-2027) / 9))
            sessions = round(x["ground_or_analogue_sessions"] * readiness)
            booked = x["booked_increments"] if year == TARGET else 0
            full = x["full_game_days"] if booked else 0
            scaled = x["scaled_game_days"] if booked else 0
            sensors = x["sensor_game_days"] if booked else 0
            robot = x["robot_game_days"] if booked else 0
            fit = (375000 if x["approved_hosts_target"] else 92000) if year == x["fit_year"] else 0
            events = x["ref_events"] if year == TARGET else 0
            validation = 1180 * events + robot * 42500
            tests = sessions * 36000
            operating = 64000 + 215000 * booked + 26800 * (full + scaled)
            total = fit + tests + validation + operating
            host = round(.28 * total)
            sponsorship = round((total-host)*x["planned_contribution_share"])
            yield {"scenario": x["scenario"], "year": year, "bookable_host_cabins_target": x["bookable_candidate_cabins"],
                   "prelaunch_sessions": sessions, "booked_host_increments_target": booked,
                   "full_play_days_target": full, "scaled_play_days_target": scaled, "sensor_days_target": sensors,
                   "robot_days_target": robot, "reference_events_target": events,
                   "equipment_and_installation": fit, "engineering_testing": tests,
                   "independent_measurement_and_robot_readiness": validation, "host_readiness_and_operations": operating,
                   "programme_cost": total, "host_cost_share_assumption": host,
                   "sponsor_commitment_target": sponsorship, "unfunded": total-host-sponsorship,
                   "target_counts_allow_sensor_endpoint": full>=3 and sensors>=2 and events==100,
                   "target_counts_allow_robot_endpoint": full>=3 and sensors>=2 and events==100 and robot>=2}


def main():
    offers = list(load("offers.csv"))
    host = list(load("programme_assumptions.csv"))
    cash = [row for offer in offers for case in CASES for row in financials(offer, case)]
    runs = defaultdict(int)
    for row in cash:
        runs[row["offer"], row["case"]] += 1
    assert len(runs) == len(offers)*len(CASES) and set(runs.values()) == {YEARS}
    archive = {
        "approved_forecast": list(engineering.approved_forecast()), "release_and_recoil": list(engineering.release()),
        "clearance_and_curve": list(engineering.clearance_and_curve()), "imaging": list(engineering.imaging()),
        "commercial_markets": list(markets(offers)), "commercial_cash": cash,
        "commercial_summary": [row for row in cash if row["year"] == TARGET],
        "funded_host_programme": list(programmes(host)),
    }
    for name, rows in archive.items():
        write_rows(HERE/"projections"/(name+".csv"), rows)


if __name__ == "__main__":
    main()
