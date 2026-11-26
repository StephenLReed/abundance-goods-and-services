"""Venue, privately funded owner and equipment supplier economics for E-126."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from math import ceil, floor
from pathlib import Path
import sys

import engineering as e

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

START, TARGET, PERIOD, RATE = 2027, 2036, 10, 0.12
FULL = "same_site_full_bundle_with_human_observer"
OBSERVER_EXTENSION = "explicitly_authorized_person_observer_replacement"


@dataclass(frozen=True)
class Scenario:
    case: str
    branch: str
    permit_delay: int
    robotics_ready: int
    demand: float
    cost: float
    prices: float


CASES = (
    Scenario("base", "base", 0, 2042, 1, 1.07, 0.95),
    Scenario("central", "central", 0, 2035, 1, 1.0, 1.0),
    Scenario("series_high", "high", 0, 2032, 1, 0.94, 1.0),
    Scenario("permit_delay_and_weak_demand", "central", 2, 2045, 0.58, 1.19, 0.90),
    Scenario("central_delayed_robotics", "central", 0, 2045, 1, 1.03, 1.0),
    Scenario("series_high_delayed_robotics", "high", 0, 2045, 1, 1.04, 1.0),
)


def read(filename, labels=(), ratios=()):
    with (HERE / filename).open(newline="") as f:
        for row in DictReader(f):
            yield {k: v if k in labels else float(v) if k in ratios else int(v) for k, v in row.items()}


def progress(target, start, year):
    if not target or year < start:
        return 0
    runway = TARGET - start + 1 if start <= TARGET else 4
    return min(target, ceil(target * (year - start + 1) / runway))


def central_site_output(x, c):
    if x["offer"] == FULL:
        # Counts for the new in-scope product. An existing lake can host other
        # paid activities, which are excluded from this price and revenue line.
        return round({"base": 0, "central": 165, "high": 320}[c.branch] * c.demand)
    if x["offer"] == OBSERVER_EXTENSION:
        return round((0 if c.branch != "high" else 320) * c.demand)
    return round(x["days_active_per_year"] * x["session_capacity_per_day"] * x["central_utilization"] * c.demand
                 * {"base": 0.72, "central": 1, "high": 1.16}[c.branch])


def venue(x, c):
    demand_key = "series" if c.branch == "high" else c.branch
    planned = x[f"launch_{c.branch}"] + c.permit_delay
    launch = max(planned, c.robotics_ready + 1) if x["offer"] == OBSERVER_EXTENSION and c.branch == "high" else planned
    scope = x[f"{demand_key}_sites"]
    if c.permit_delay:
        scope = floor(scope * 0.7)
    target_pace = central_site_output(x, c)
    operating_sites = previous_wc = cash = peak = pv = 0
    for year in range(START, launch + PERIOD):
        count = progress(scope, launch, year)
        plus = count - operating_sites
        site_years = operating_sites + plus / 2
        operating_sites = count
        if year < planned:
            design = x["design_and_qualification"] * c.cost / (planned - START)
        else:
            design = 0
        # Fixed physical responder and observer costs remain present after robot release.
        staffing = site_years * x["incremental_retained_staff_per_active_site"] * c.cost
        fixed_site = site_years * x["venue_annual_fixed_cost"] * c.cost
        completed = round(site_years * min(target_pace, x["days_active_per_year"] * x["session_capacity_per_day"]))
        unit = x["variable_unit_cost"] * c.cost
        if year >= c.robotics_ready:
            unit *= 1 - x["robot_eligible_variable_fraction"]
        variable = completed * unit
        capital = plus * x["site_capex"] * c.cost
        overhead = x["initial_annual_network_overhead"] * c.cost * (1 if count else 0.36)
        revenue = completed * x["net_admission_per_completed_unit"] * c.prices
        current_wc = revenue * 0.075
        expense = design + staffing + fixed_site + variable + capital + overhead
        profit = revenue - expense - (current_wc - previous_wc)
        previous_wc = current_wc
        cash += profit
        peak = max(peak, -cash)
        pv += profit / (1 + RATE) ** (year - START)
        cost_per_mature_site = (x["incremental_retained_staff_per_active_site"]+x["venue_annual_fixed_cost"]) * c.cost
        market_unit_price = x["net_admission_per_completed_unit"] * c.prices
        yield {
            "offer": x["offer"], "case": c.case, "year": year,
            "operating_year_as_scheduled": max(0, year-launch+1), "possible_first_commercial_year": launch,
            "new_sites": plus, "active_sites_at_year_end": count, "paid_completed_activity": completed,
            "retained_staff_preserved": round(staffing), "fixed_site_opex": round(fixed_site),
            "independent_design_and_authority": round(design), "capital_site_fit_and_equipment": round(capital),
            "receipts": round(revenue), "expense_before_working_capital": round(expense), "net_cash": round(profit),
            "mature_site_min_sessions_for_direct_opex_at_modeled_fee": ceil(cost_per_mature_site/(market_unit_price-unit)),
            "mature_site_fare_for_direct_opex_at_planned_sessions": round(cost_per_mature_site / target_pace + unit, 2) if target_pace else "",
            "peak_external_cash": round(peak), "cumulative_pv_2027": round(pv),
        }


def supplier(x, c):
    branch = "series" if c.branch == "high" else c.branch
    launch = x[f"launch_{c.branch}"] + c.permit_delay
    goals = [round(x[f"{branch}_{n}"] * c.demand) for n in ("us", "foreign")]
    active = [0, 0]
    cash = pv = peak = prior_wc = 0
    for year in range(START, launch + PERIOD):
        fixed = x["core_annual_opex"] * c.cost
        initial = 0
        new = [0, 0]
        used = 0
        if year < launch:
            initial = x["initial_development"] * c.cost / (launch - START)
            fixed *= 0.36
        else:
            kept = [round(n * 0.924) for n in active]
            caps = (x["us_installed_ceiling"], x["foreign_installed_ceiling"])
            demand = [max(0, min(cap, progress(goal, launch, year)) - count)
                      for cap, goal, count in zip(caps, goals, kept)]
            capacity = x["manual_new_annual_capacity"]
            if year >= c.robotics_ready:
                capacity += x["robot_extra_install_capacity"]
            if sum(demand) > capacity:
                new[0] = min(demand[0], round(capacity * demand[0] / sum(demand)))
                new[1] = min(demand[1], capacity - new[0])
            else:
                new = demand
            latest = [r + a for r, a in zip(kept, new)]
            used = (sum(latest) + sum(active)) / 2
            active = latest
            fixed *= 1.026 ** (year - launch)
        sale = (x["install_fee"] * (new[0] + 0.94*new[1]) + used*x["annual_fee"]) * c.prices
        physical_discount = 1 - x["robot_eligible_delivery_fraction"] if year >= c.robotics_ready else 1
        expenses = (sum(new)*x["install_cost"]*physical_discount + used*x["recurring_cost"]) * c.cost + fixed + initial
        wc = sale * 0.082
        earnings = sale - expenses - (wc - prior_wc)
        prior_wc = wc
        cash += earnings
        peak = max(peak, -cash)
        pv += earnings / (1+RATE)**(year-START)
        yield {"offer": x["offer"], "case": c.case, "year": year,
               "operating_year_as_scheduled": max(0, year-launch+1), "possible_first_commercial_year": launch,
               "new_us_accounts": new[0], "new_foreign_accounts": new[1], "us_paid_stock": active[0],
               "foreign_paid_stock": active[1], "receipts": round(sale), "expense_before_working_capital": round(expenses),
               "net_cash": round(earnings), "peak_external_cash": round(peak), "cumulative_pv_2027": round(pv)}


def market(venues, suppliers):
    for x in venues:
        annual = round(x["days_active_per_year"] * x["session_capacity_per_day"] * x["central_utilization"])
        # Addressable capacity is a separate denominator from observed 2036 paid sessions.
        yield {"offer": x["offer"], "unit": x["paid_unit"], "us_addressable_sites_or_accounts": x["us_candidate_sites"],
               "other_country_sites_or_accounts": x["other_country_candidate_sites"], "annual_activities_per_us_site": annual,
               "us_unconstrained_annual_gross_tam": annual * x["modeled_price"] * x["us_candidate_sites"],
               "global_annualized_tam_at_common_price": annual*x["modeled_price"]*(x["us_candidate_sites"]+x["other_country_candidate_sites"])}
    for x in suppliers:
        yield {"offer": x["offer"], "unit": x["paid_unit"], "us_addressable_sites_or_accounts": x["us_installed_ceiling"],
               "other_country_sites_or_accounts": x["foreign_installed_ceiling"], "annual_activities_per_us_site": "",
               "us_unconstrained_annual_gross_tam": x["annual_fee"] * x["us_installed_ceiling"],
               "global_annualized_tam_at_common_price": x["annual_fee"] * (x["us_installed_ceiling"]+x["foreign_installed_ceiling"])}


def private_program():
    for case, first, owners in (("base", 2036, 0), ("central", 2034, 1), ("series_high", 2034, 5),
                                ("series_high_robotics_delayed", 2046, 5)):
        prior = present = 0
        for year in range(START, first + PERIOD):
            count = progress(owners, first, year)
            additions = count - prior
            hull_years = (prior + count) / 2
            readiness = min(first, 2034)
            development = (360000 if owners==5 else 85000 if owners else 34000) if START <= year < readiness else 0
            interim = owners * 18000 if readiness <= year < first else 0
            equipment = additions * (348000 + 79000 + 48000)
            private_sessions = round(80 * hull_years)
            support = hull_years * 137000 + private_sessions * 47
            total = development + interim + equipment + support
            present += total / 1.09 ** (year-START)
            yield {"case": case, "year": year, "operator_ready_year": first, "new_unique_boats": additions, "active_boats_end": count,
                   "paid_qualifying_sessions": 0, "private_family_sessions": private_sessions,
                   "boat_binding_station_and_aerial_gear": equipment, "seasonal_operating_support": round(support),
                   "development_and_retainer": development+interim, "owner_cash_need": round(total), "owner_disbursement_pv_2027": round(present)}
            prior = count


def summarize(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["offer"], row["case"]].append(row)
    for flow in grouped.values():
        result = next(r for r in flow if r["year"]==TARGET)
        yield {**result, "ten_year_npv_2027": flow[-1]["cumulative_pv_2027"], "ten_year_peak_external_cash": flow[-1]["peak_external_cash"]}


def adoption(rows):
    for r in rows:
        for stress, use, air in (("planned", 1, 1), ("demand_or_weather_halved", 0.50, 1), ("aerial_capacity_lost_half", 1, 0.50)):
            paid, private = (floor(r[k]*use) for k in ("paid_sessions_per_site", "private_sessions_per_household"))
            drone = min(max(paid, private), floor(r["site_supported_drone_sessions"]*use*air))
            sites = r["participating_site_or_household"]
            distinct = floor(r["distinct_riders_per_license"]*use)
            audits = min(max(paid, private), floor(r["site_physical_binding_audits"]*use))
            yield {"case": r["case"], "market_scope": r["market_scope"], "sensitivity": stress, "sites_or_households": sites,
                   "paid_sessions_per_site": paid, "distinct_per_site": distinct, "private_sessions_per_household": private,
                   "paid_national_sessions_if_site_delivery_matches": sites * paid, "private_total_sessions": sites * private,
                   "usable_aerial_observations_per_site": drone, "binding_audits_per_site": audits,
                   "could_score_tow_demand_floor": sites>=2 and paid>=100 and distinct>=30 and r["qualifying_use_months"]>=3,
                   "could_score_full_if_all_authorizations_and_recovery_and_fit_quality_hold": (
                       sites>=2 and paid>=100 and distinct>=30 and r["qualifying_use_months"]>=3 and drone>=100 and audits>=50
                   )}


def site_financing(venues):
    x = next(v for v in venues if v["offer"] == FULL)
    full = CASES[2]
    planned_sessions = central_site_output(x, full)
    for cost_share, label in ((1.0, "dedicated_site_and_staff"), (0.65, "attached_venue_with_some_shared_coverage"),
                              (0.35, "attached_venue_with_majority_of_cost_allocated_to_other_activities")):
        fixed_and_staff = (x["venue_annual_fixed_cost"] + x["incremental_retained_staff_per_active_site"]) * full.cost * cost_share
        unit = x["variable_unit_cost"] * full.cost * (1 - x["robot_eligible_variable_fraction"])
        for fare in (x["net_admission_per_completed_unit"], 190):
            revenue = fare * planned_sessions
            direct = fixed_and_staff + unit * planned_sessions
            yield {"case": label, "local_cost_share_allocated_to_ski_program": cost_share,
                   "expected_paid_sessions_per_mature_venue": planned_sessions, "net_receipt_each": fare,
                   "receipts": round(revenue), "direct_site_and_staff_cost": round(direct),
                   "unit_net_fare_required_cover_direct_operating_expense": round(direct / planned_sessions, 2),
                   "direct_operating_gap_before_network_or_capital": round(max(0, direct - revenue)),
                   "spare_staff_and_emergency_demand_must_be_separately_reserved": True}


def main():
    venues = list(read("venue_assumptions.csv", {"offer","paid_unit"}, {"central_utilization","robot_eligible_variable_fraction"}))
    suppliers = list(read("supplier_assumptions.csv", {"offer","paid_unit"}, {"robot_eligible_delivery_fraction"}))
    national = list(read("series_assumptions.csv", {"case","market_scope","scope_description"}))
    venue_cash = [r for x in venues for c in CASES for r in venue(x,c)]
    supplier_cash = [r for x in suppliers for c in CASES for r in supplier(x,c)]
    tables = {
        "original_forecast": list(e.forecast()), "movement_before_response": list(e.motion()),
        "aircraft_coverage": list(e.aerial_capacity()), "detector_precision_sensitivity": list(e.observation_calibration()),
        "observational_evidence_bounds": list(e.evidence_bounds()), "series_and_reference_adoption": list(adoption(national)),
        "market_ceilings": list(market(venues,suppliers)), "venue_cash": venue_cash, "venue_summary": list(summarize(venue_cash)),
        "supplier_cash": supplier_cash, "supplier_summary": list(summarize(supplier_cash)),
        "private_family_program": list(private_program()), "site_coshare_and_pricing": list(site_financing(venues)),
    }
    for caption, rows in tables.items():
        write_rows(HERE/"projections"/f"{caption}.csv",rows)


if __name__ == "__main__":
    main()
