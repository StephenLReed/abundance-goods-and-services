"""US and export supply, separate yacht owner funding, and marine system sizing."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from math import ceil
from pathlib import Path
import sys

import operations as ops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

START, TARGET, TERM = 2027, 2036, 10


@dataclass(frozen=True)
class Case:
    label: str
    adoption: str
    permission_delay: int
    robots: int
    cost_weight: float
    price_weight: float


CASES = (
    Case("base", "base", 0, 2041, 1.09, 0.95),
    Case("central", "central", 0, 2035, 1.0, 1.0),
    Case("series_high", "high", 0, 2032, 0.94, 1.03),
    Case("weak_demand_late_permission", "base", 2, 2045, 1.24, 0.87),
    Case("central_physical_automation_delayed", "central", 0, 2043, 1.02, 1.0),
    Case("series_high_physical_automation_delayed", "high", 0, 2043, 1.03, 1.03),
)


def read(filename):
    with (HERE / filename).open(newline="") as f:
        for r in DictReader(f):
            yield {
                k: v if k in {"offer", "primary_unit", "case"}
                else float(v) if k == "robot_cost_fraction" else int(v)
                for k, v in r.items()
            }


def rollout(goal, first, year):
    if year < first or not goal:
        return 0
    period = TARGET - first + 1 if first <= TARGET else 4
    ramp = min(1.0, (year - first + 0.65) / period)
    return min(goal, ceil(ramp * goal)) if year < TARGET else (
        goal if first <= TARGET else min(goal, ceil(ramp * goal))
    )


def vendor(x, spec):
    first = x[f"{spec.adoption}_first"] + spec.permission_delay
    adoption_key = spec.adoption
    wanted_us = x[f"us_{adoption_key}"]
    wanted_foreign = x[f"foreign_{adoption_key}"]
    active_us = active_foreign = 0
    cash = pv = peak = previous_wc = 0
    for year in range(START, first + TERM):
        integration_cash = 0
        fixed = x["annual_program_opex"] * spec.cost_weight
        new_us = new_foreign = billed_us = billed_foreign = spare_capacity = 0
        if year < first:
            integration_cash = x["initial_development"] * spec.cost_weight / (first - START)
            fixed *= 0.38
        else:
            kept_us, kept_foreign = round(0.946 * active_us), round(0.946 * active_foreign)
            caps = (x["us_stock_ceiling"], x["outside_us_stock_ceiling"])
            need_us = max(0, min(rollout(wanted_us, first, year), caps[0]) - kept_us)
            need_foreign = max(0, min(rollout(wanted_foreign, first, year), caps[1]) - kept_foreign)
            factory_ceiling = x["technician_capacity_year"]
            production_cap = factory_ceiling + (ceil(factory_ceiling * 0.40) if year >= spec.robots else 0)
            required = need_us + need_foreign
            if required > production_cap:
                new_us = min(need_us, round(need_us * production_cap / required))
                new_foreign = min(need_foreign, production_cap - new_us)
            else:
                new_us, new_foreign = need_us, need_foreign
            spare_capacity = production_cap - new_us - new_foreign
            updated_us = kept_us + new_us
            updated_foreign = kept_foreign + new_foreign
            billed_us = (active_us + updated_us) / 2
            billed_foreign = (active_foreign + updated_foreign) / 2
            active_us, active_foreign = updated_us, updated_foreign
            fixed *= 1.031 ** (year - first)
        installation_revenue = spec.price_weight * x["installation_usd"] * (new_us + new_foreign * 0.92)
        annual_revenue = spec.price_weight * x["annual_account_usd"] * (billed_us + billed_foreign * 0.93)
        automation = 1 - x["robot_cost_fraction"] if year >= spec.robots else 1
        new_cost = (new_us + new_foreign) * x["installation_cost"] * spec.cost_weight * automation
        recurring_cost = (billed_us + billed_foreign) * x["annual_account_cost"] * spec.cost_weight * (0.94 if year >= spec.robots else 1)
        total_revenue = installation_revenue + annual_revenue
        costs = fixed + integration_cash + new_cost + recurring_cost
        wc = total_revenue * 0.09
        delta = total_revenue - costs - (wc - previous_wc)
        cash += delta
        pv += delta / 1.12 ** (year - START)
        peak = max(peak, -cash)
        previous_wc = wc
        yield {
            "offer": x["offer"], "case": spec.label, "year": year, "sales_year": max(0, year-first+1),
            "new_us": new_us, "active_us": active_us, "new_export": new_foreign, "active_export": active_foreign,
            "unused_qualified_annual_integration_capacity": spare_capacity,
            "installation_revenue": round(installation_revenue), "service_revenue": round(annual_revenue),
            "total_revenue": round(total_revenue), "cash_before_charges_to_working_capital": round(costs),
            "development": round(integration_cash), "annual_net_cash": round(delta),
            "peak_external_cash": round(peak), "cumulative_npv_2027": round(pv),
        }


def owner_program(x):
    high = x["case"].startswith("series_high")
    # Physical emergency, machinery and hospitality dependencies apply to the
    # crew-free canon vessels. Supported staffed ships have their own earlier gate.
    first = max(x["readiness_year"], x["robotics_ready"] + 2) if high else x["readiness_year"]
    target = x["target_active_hulls_at_2036"]
    prior = total = pv = 0
    for year in range(START, first + TERM):
        allowed = rollout(target, first, year)
        additions = allowed - prior
        mean_hulls = prior + additions / 2
        prior = allowed
        ports = 2 * additions
        watch_core = x["always_staffed_shore_core_seats"]
        watch_surge = x["extra_surged_seats"]
        qualified_seat_fte = ((watch_core + watch_surge * 0.45) * 168 * 1.22 / 40) if allowed else 0
        paying = allowed > 0
        fte_cost = qualified_seat_fte * x["annual_landed_cost_per_operator"]
        support = x["other_annual_centre_support"] if paying else 0
        centre_build = (
            x["shared_centre_build_cost"] / (x["readiness_year"] - START)
            if year < x["readiness_year"] else 0
        )
        late_retainer = x["other_annual_centre_support"] * 0.28 if high and x["readiness_year"] <= year < first else 0
        install = additions * x["uniform_integration_fee_per_hull"] + ports * x["per_approved_route_pair_review_cost"]
        operating = fte_cost + support + mean_hulls * x["recurring_per_hull_interfaces_and_connectivity"]
        cash = centre_build + late_retainer + install + operating
        total += cash
        pv += cash / 1.09 ** (year - START)
        yield {
            "case": x["case"], "year": year, "first_possible_operation": first, "new_hulls": additions,
            "active_hulls_at_year_end": allowed, "new_route_pair_reviews": ports,
            "permanent_centre_core_seats_active": watch_core if paying else 0,
            "peak_surge_seats_on_demand_active": watch_surge if paying else 0,
            "compressed_paid_staffing_fte": round(qualified_seat_fte, 3),
            "owner_operations_outlays": round(operating), "centre_build": round(centre_build),
            "centre_retainer_in_approval_delay": round(late_retainer),
            "system_integration_and_route_review": round(install),
            "total_owner_bridge_disbursement": round(cash), "cumulative_owner_bridge_cash": round(total),
            "pv_owner_bridge_2027": round(pv),
        }


def market(offers):
    for x in offers:
        u = x["us_stock_ceiling"]
        g = u + x["outside_us_stock_ceiling"]
        yield {
            "offer": x["offer"], "unit": x["primary_unit"], "domestic_installed_market_ceiling": u,
            "worldwide_installed_market_ceiling": g, "domestic_annual_support_ceiling": u * x["annual_account_usd"],
            "worldwide_annual_support_ceiling": g * x["annual_account_usd"],
            "domestic_installed_base_conversion_ceiling": u * x["installation_usd"],
            "domestic_annual_new_or_retrofit_budget_at_ten_years": u * x["installation_usd"] // 10,
        }


def summaries(rows, identifiers, pv):
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[k] for k in identifiers)].append(row)
    for series in grouped.values():
        current = next(x for x in series if x["year"] == TARGET)
        yield {**current, "last_cash_year": series[-1]["year"], f"horizon_end_{pv}": series[-1][pv]}


def main():
    offers = list(read("assumptions.csv"))
    owners = [r for x in read("owner_assumptions.csv") for r in owner_program(x)]
    vendors = [r for x in offers for c in CASES for r in vendor(x, c)]
    tables = {
        "original_forecast": list(ops.replay()), "transit_distance_during_link_delay": list(ops.raw_motion()),
        "shared_link_unavailability": list(ops.link()), "visual_and_telemetry_bandwidth": list(ops.bandwidth()),
        "timed_local_pilotage_and_fallback": list(ops.passage_modes()), "staffing_and_overlap": list(ops.staffing()),
        "five_hull_series_watch_requirements": list(ops.fleet()),
        "supplier_market": list(market(offers)), "supplier_cash": vendors,
        "supplier_2036_summary": list(summaries(vendors, ("offer", "case"), "cumulative_npv_2027")),
        "owner_bridge_program": owners, "owner_2036_summary": list(summaries(owners, ("case",), "pv_owner_bridge_2027")),
    }
    for table, rows in tables.items():
        write_rows(HERE / "projections" / f"{table}.csv", rows)


if __name__ == "__main__":
    main()
