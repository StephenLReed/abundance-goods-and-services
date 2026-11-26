"""Owner-funded and supplier economics in constant 2026 U.S. dollars."""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil
from pathlib import Path
import sys

import fleet_operations as ops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

BASE_YEAR, TARGET, OPERATING_YEARS = 2027, 2036, 10
OWNER_DISCOUNT, SUPPLIER_DISCOUNT = 0.09, 0.12


@dataclass(frozen=True)
class Case:
    name: str
    adoption: str
    approval_delay: int
    robotics_ready: int
    costs: float
    install_price: float = 1


CASES = (
    Case("base", "base", 1, 2041, 1.12, 0.96),
    Case("central", "central", 0, 2035, 1.0),
    Case("series_high", "high", 0, 2032, 0.92, 1.02),
    Case("authority_delayed_and_cost_overrun", "central", 3, 2040, 1.23, 0.89),
    Case("central_robotics_delayed", "central", 0, 2043, 1.04),
    Case("series_high_robotics_delayed", "high", 0, 2043, 1.02, 1.02),
)


def owner_inputs():
    strings = {"embodiment", "normal_paid_operating_model"}
    for row in ops.read("owner_assumptions.csv"):
        yield {k: v if k in strings else int(v) for k, v in row.items()}


def vendor_inputs():
    strings = {"offer", "account_definition"}
    for row in ops.read("provider_assumptions.csv"):
        yield {k: v if k in strings else int(v) for k, v in row.items()}


def active_plan(goal, first, year, gate_year=TARGET):
    if year < first or not goal:
        return 0
    years_to_target = max(1, gate_year - first + 1)
    # Late approval preserves a plausible rollout pace and does not create busy
    # schedules or sales in the years before a ship is released.
    if first > gate_year:
        years_to_target = 4
    return min(goal, ceil(goal * (year - first + 1) / years_to_target))


def unit_operations(x, automated):
    asset = x["comparison_asset_value"]
    empty_nm = x["empty_crossings"] * x["crossing_nm"] + x["local_reposition_legs"] * x["local_nm_per_leg"]
    occupied_nm = x["nearshore_guest_legs"] * x["route_nm_when_guests_aboard"]
    anchored_nights = x["anchor_guest_visits"] * x["nights_per_visit"]
    total_energy = sum((
        ops.propulsion(empty_nm, ops.NORMAL_SPEED_KNOTS, 0.8)[2],
        ops.propulsion(occupied_nm, ops.NORMAL_SPEED_KNOTS, 1.5)[2],
        anchored_nights * 24 * 1.5,
        (365 - anchored_nights - (empty_nm + occupied_nm) / ops.NORMAL_SPEED_KNOTS / 24) * 24 * 0.45,
    ))
    local_person_cost = x["local_person_positions"] * 218_000
    remote_watch = ops.year_round_fte(x["continuous_shore_seats"]) * 246_000
    guests = anchored_nights * x["guests_per_visit"]
    berth_and_provisions = 3_200_000 + 930 * guests
    engineering_and_maintenance = 0.014 * asset
    ins = 0.0035 * asset
    automation_maintenance = x["incremental_integration_capex"] * 0.018 if automated else 0
    return {
        "guest_nights_at_anchor_per_hull": guests,
        "delivered_energy_mwh_per_hull": round(total_energy),
        "fuel_landed_cost_per_hull": round(total_energy * 272),
        "local_positions_and_relief_cost": local_person_cost,
        "remote_watch_cost": round(remote_watch),
        "turnaround_and_provisioning_cost": round(berth_and_provisions * (0.84 if automated else 1)),
        "physical_responder_retainer": x["first_response_contract_usd_per_year"],
        "annual_insurance_cost": round(ins),
        "routine_ship_cost": round(engineering_and_maintenance * (0.93 if automated else 1)),
        "automation_maintenance": round(automation_maintenance),
        "major_refit_reserve": round(asset * 0.0045),
    }


def owner_schedule(x, case, *, energy_cost_multiplier=1):
    goal = x[f"hulls_in_2036_{case.adoption}"]
    gate = x["series_first_operation"] if case.adoption == "high" else x["central_first_operation"]
    planned_first = gate + case.approval_delay
    # When guest-only occupancy relies on physical fallback replacements, wait
    # for a separate classification and operator acceptance period.
    needs_robots = x["normal_paid_operating_model"] in {
        "conditional_crew_free_empty_plus_anchor", "conditional_crew_free_guest_passage"
    }
    first = max(planned_first, case.robotics_ready + 2) if needs_robots else planned_first
    prior = 0
    total = present = 0
    new_hull_program = x["normal_paid_operating_model"] == "conditional_crew_free_empty_plus_anchor"
    stake = x["comparison_asset_value"] if new_hull_program else 0
    one_time = x["incremental_integration_capex"]
    front_eng_share = 0.24 if goal else 0
    yard_build_period = 4 if needs_robots else 2
    planned_targets = {year: active_plan(goal, planned_first, year) for year in range(planned_first, planned_first + 5)}
    for year in range(BASE_YEAR, first + OPERATING_YEARS):
        current = active_plan(goal, first, year)
        additions = current - prior
        average_hulls = prior + 0.5 * additions
        yard_assets = sum(
            (planned_targets[finish] - planned_targets.get(finish - 1, 0)) * stake / yard_build_period
            for finish in planned_targets if finish - yard_build_period <= year < finish
        )
        prep = (
            goal * one_time * front_eng_share / (planned_first - BASE_YEAR)
            if BASE_YEAR <= year < planned_first else 0
        )
        new_integration = additions * one_time * (1 - front_eng_share)
        delivered_plan = active_plan(goal, planned_first, year)
        on_hold = max(0, delivered_plan - current)
        idle_custody = on_hold * (stake * 0.009 + one_time * 0.013)
        unit = unit_operations(x, year >= case.robotics_ready)
        operating = (sum(value for key, value in unit.items()
                         if key not in {"guest_nights_at_anchor_per_hull", "delivered_energy_mwh_per_hull",
                                        "fuel_landed_cost_per_hull"})
                     + unit["fuel_landed_cost_per_hull"] * energy_cost_multiplier)
        operating *= average_hulls * case.costs
        reserve = unit["major_refit_reserve"] * average_hulls * case.costs
        outlay = operating + yard_assets + (prep + new_integration + idle_custody) * case.costs
        total += outlay
        present += outlay / (1 + OWNER_DISCOUNT) ** (year - BASE_YEAR)
        replacement_cost = current * x["comparison_asset_value"]
        yield {
            "embodiment": x["embodiment"], "case": case.name,
            "year": year, "years_since_first_release": max(0, year - first + 1),
            "planned_first_operation": planned_first, "first_possible_approved_operation": first,
            "authorized_operating_hulls_end": current, "actual_newly_integrated_hulls": additions, "ready_in_yard_but_on_hold": on_hold,
            "vessel_asset_procurement_cash": round(yard_assets),
            "development_and_acceptance_cash": round(prep * case.costs),
            "new_classified_equipment_and_installation": round(new_integration * case.costs),
            "idle_custody_on_delayed_hulls": round(idle_custody * case.costs),
            "operation_and_major_refit_reserve_cash": round(operating),
            "major_refit_reserve_included_above": round(reserve),
            "annual_guest_nights_at_anchor": round(average_hulls * unit["guest_nights_at_anchor_per_hull"]),
            "annual_guest_legs_underway": round(average_hulls * x["nearshore_guest_legs"]),
            "annual_empty_transit_legs": round(average_hulls * (x["local_reposition_legs"] + x["empty_crossings"])),
            "illustrative_asset_value_in_operation": replacement_cost,
            "guest_revenue": 0, "required_owner_disbursement_or_reserve_contribution": round(outlay),
            "cumulative_owner_disbursement": round(total), "pv_owner_disbursement_2027": round(present),
        }
        prior = current


def provider_schedule(offer, case):
    goals = (offer[f"{case.adoption}_us_by_2036"], offer[f"{case.adoption}_non_us_by_2036"])
    first = offer["central_first_sale"] + case.approval_delay
    if offer["offer"] == "unoccupied_voyage_and_engineering_assurance" and case.adoption == "high":
        # Partnered staffed work can be sold earlier, but counted unoccupied
        # integrations wait for a qualifying support system.
        first = max(first, case.robotics_ready + 1)
    caps = (offer["us_addressable_accounts"], offer["other_country_addressable_accounts"])
    active = (0, 0)
    prior_wc = cash = pv = peak = 0
    for year in range(BASE_YEAR, first + OPERATING_YEARS):
        upfront = 0
        fixed = offer["build_fixed_opex"] * case.costs
        installs = (0, 0)
        cohort = (0, 0)
        if year < first:
            upfront = offer["initial_engineering_cost"] * case.costs / (first - BASE_YEAR)
            fixed *= 0.32
        else:
            yearly_target = tuple(active_plan(goal, first, year) for goal in goals)
            retained = tuple(round(n * 0.945) for n in active)
            installs = tuple(max(0, min(cap - have, target - have)) for cap, have, target in zip(caps, retained, yearly_target))
            after = tuple(n + add for n, add in zip(retained, installs))
            cohort = tuple((beg + end) / 2 for beg, end in zip(active, after))
            active = after
            fixed *= 1.022 ** (year - first)
        automation_factor = 0.88 if year >= case.robotics_ready else 1
        installation_revenue = case.install_price * offer["new_integration_fee"] * (installs[0] + 0.94 * installs[1])
        recurring_revenue = case.install_price * offer["annual_service_fee"] * (cohort[0] + 0.93 * cohort[1])
        field_cost = sum(installs) * offer["delivery_cash_cost"] * case.costs * automation_factor
        service_cost = sum(cohort) * offer["annual_service_cash_cost"] * case.costs * automation_factor
        wc = sum(installs) * offer["new_account_working_capital_per_contract"] + recurring_revenue * 0.07
        outlay = field_cost + service_cost + fixed + upfront
        cf = installation_revenue + recurring_revenue - outlay - (wc - prior_wc)
        cash += cf
        pv += cf / (1 + SUPPLIER_DISCOUNT) ** (year - BASE_YEAR)
        peak = max(peak, -cash)
        prior_wc = wc
        yield {
            "offer": offer["offer"], "case": case.name, "year": year,
            "sales_year": max(0, year - first + 1), "first_possible_sale": first,
            "new_us_integrations": installs[0], "new_non_us_integrations": installs[1],
            "paid_us_support_accounts_end": active[0], "paid_non_us_support_accounts_end": active[1],
            "installation_revenue": round(installation_revenue), "recurring_support_revenue": round(recurring_revenue),
            "total_revenue": round(installation_revenue + recurring_revenue), "total_outlay_before_wc": round(outlay),
            "net_operating_cash": round(cf), "cumulative_cash": round(cash),
            "pv_cash_2027": round(pv), "peak_external_cash": round(peak),
        }


def size_supplier_market(offers):
    for s in offers:
        us, abroad = s["us_addressable_accounts"], s["other_country_addressable_accounts"]
        max_install_per_year = ceil(us / 12)
        yield {
            "offer": s["offer"], "account": s["account_definition"], "us_addressable_stock": us, "other_country_addressable_stock": abroad,
            "us_annual_support_ceiling": us * s["annual_service_fee"],
            "one_time_us_integration_ceiling_for_stock": us * s["new_integration_fee"],
            "us_annual_integration_ceiling_at_twelve_year_refresh": max_install_per_year * s["new_integration_fee"],
            "non_us_annual_support_ceiling": abroad * s["annual_service_fee"],
        }


def owner_market(embodiments):
    for x in embodiments:
        domestic = x["potential_us_using_hulls"]
        rest_of_world = x["potential_other_country_hulls"]
        yield {
            "embodiment": x["embodiment"], "illustrative_us_using_hull_ceiling": domestic,
            "illustrative_other_country_hull_ceiling": rest_of_world,
            "incremental_equipment_and_install_total_us_ceiling": domestic * x["incremental_integration_capex"],
            "incremental_equipment_and_install_total_global_ceiling": (domestic + rest_of_world) * x["incremental_integration_capex"],
            "capital_base_of_us_assets_using_hypothesis": domestic * x["comparison_asset_value"],
            "annual_us_owner_opex_and_reserve_ceiling_unautomated": domestic * sum(
                cost for name, cost in unit_operations(x, False).items()
                if name not in {"guest_nights_at_anchor_per_hull", "delivered_energy_mwh_per_hull"}
            ),
        }


def summarize(rows, identifier, total):
    books = defaultdict(list)
    for r in rows:
        books[r[identifier], r["case"]].append(r)
    for b in books.values():
        current = next(r for r in b if r["year"] == TARGET)
        yield {**current, "end_of_projection_year": b[-1]["year"], f"end_of_projection_{total}": b[-1][total]}


def stress(embodiments):
    selected = [x for x in embodiments if x["normal_paid_operating_model"].startswith("conditional")]
    for x in selected:
        for label, factor in (("central_energy_contract_price", 1.0), ("doubling_fuel_cost", 2.0), ("fuel_cost_reduced_35_pct", 0.65)):
            rows = list(owner_schedule(x, CASES[2], energy_cost_multiplier=factor))
            current = next(r for r in rows if r["year"] == TARGET)
            yield {
                "embodiment": x["embodiment"], "case": label, "energy_cost_multiplier": factor,
                "2036_operating_and_reserve_need": current["operation_and_major_refit_reserve_cash"],
                "total_ten_operational_year_pv_owner_need": rows[-1]["pv_owner_disbursement_2027"],
            }


def main():
    embodiments, offers = list(owner_inputs()), list(vendor_inputs())
    owner = [row for x in embodiments for case in CASES for row in owner_schedule(x, case)]
    provider = [row for x in offers for case in CASES for row in provider_schedule(x, case)]
    projections = {
        "original_forecast": list(ops.original_probability_rows()),
        "historic_orderbook_inputs": list(ops.read("MY00-orderbook-observations.csv", ops.SOURCE)),
        "fleet_and_passages_series_target": list(ops.fleet_rows()),
        "propulsion_and_hotel_duty": list(ops.power_rows()),
        "battery_ride_through": list(ops.battery_rows()),
        "shore_response_sensitivity": list(ops.response_rows()),
        "operator_staffing": list(ops.watch_rows()),
        "per_hull_unit_economics": [
            {"embodiment": x["embodiment"], "qualified_physical_automation_active": automated, **unit_operations(x, automated)}
            for x in embodiments for automated in (False, True)
        ],
        "owner_market_ceiling": list(owner_market(embodiments)),
        "owner_outlays": owner, "owner_summary": list(summarize(owner, "embodiment", "pv_owner_disbursement_2027")),
        "variant_energy_price_stress": list(stress(embodiments)), "supplier_cash_flow": provider,
        "supplier_summary": list(summarize(provider, "offer", "pv_cash_2027")),
        "supplier_market_ceiling": list(size_supplier_market(offers)),
    }
    for name, rows in projections.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
