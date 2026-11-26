"""Reproducible technical, sales, club-network and funding cases for E-124."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from math import ceil, floor
from itertools import product
from pathlib import Path
import sys

import engineering as e

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

START, TARGET, TERM = 2027, 2036, 10


@dataclass(frozen=True)
class Case:
    name: str
    adoption: str
    cost: float
    price: float
    delay: int
    robotics: int
    demand: float = 1.0


CASES = (
    Case("base", "base", 1.08, 0.97, 0, 2042),
    Case("central", "central", 1.0, 1.0, 0, 2035),
    Case("series_high", "high", 0.90, 0.97, 0, 2031),
    Case("weak_demand_and_slow_acceptance", "central", 1.20, 0.86, 2, 2047, 0.5),
    Case("central_delayed_physical_automation", "central", 1.04, 1.0, 0, 2045),
    Case("series_high_delayed_physical_automation", "high", 1.02, 0.97, 0, 2045),
)


def data(name, labels, ratios=()):
    with (HERE / name).open(newline="") as handle:
        for row in DictReader(handle):
            yield {key: value if key in labels else float(value) if key in ratios else int(value)
                   for key, value in row.items()}


def yearly_goal(total, launch, year):
    """Fraction of a launch-to-2036 campaign planned cumulative by each year."""
    if total == 0 or year < launch:
        return 0
    planned_years = max(1, TARGET - launch + 1)
    if year <= TARGET:
        return ceil(total * ((year - launch + 1) / planned_years) ** 1.25)
    continuing_rate = max(1, round(total / (planned_years + 1)))
    return total + continuing_rate * (year - TARGET)


def vendor(x, c):
    first = x[f"first_{c.adoption}"] + c.delay
    sales_cumulative = [0, 0]
    active = [0, 0]
    replaceable_club = x["site_addressable_us_stock"] > 0
    desired = [round(x[f"target_{where}_{c.adoption}"] * c.demand) for where in ("us", "foreign")]
    caps = (x["annual_us_market_ceiling"], x["annual_foreign_market_ceiling"])
    cash = peak = pv = previous_wc = 0
    for year in range(START, first + TERM):
        new = [0, 0]
        gross_starts = production_cap = 0
        fixed = x["fixed_annual_opex"] * c.cost
        design = tools = 0
        paid_active = [0.0, 0.0]
        learning = 1.0
        if year < first:
            fixed *= 0.40
            design = x["development_budget"] * c.cost / (first - START)
        else:
            if year == first:
                tools = x["tooling_in_release_year"] * c.cost
            demand = [max(0, min(cap, yearly_goal(target, first, year) - count))
                      for cap, target, count in zip(caps, desired, sales_cumulative)]
            gross_capacity = x["annual_manual_gross_capacity"] + (
                x["early_qualified_robot_additional_annual_capacity"] if year >= c.robotics else 0
            )
            production_cap = floor(gross_capacity * x["production_yield"])
            total_intent = sum(demand)
            if total_intent > production_cap:
                new[0] = min(demand[0], round(production_cap * demand[0] / total_intent))
                new[1] = min(demand[1], production_cap - new[0])
            else:
                new = demand
            gross_starts = ceil(sum(new) / x["production_yield"])
            prior_deliveries = sum(sales_cumulative)
            learning = max(0.88, min(1.0, ((prior_deliveries + 25) / 50) ** -0.07))
            sales_cumulative = [total + add for total, add in zip(sales_cumulative, new)]
            churn = 0.10 if replaceable_club else 0.045
            current = [
                min(x["site_addressable_us_stock"], retained + inc) if replaceable_club and i == 0 else retained + inc
                for i, (retained, inc) in enumerate(zip((round(n * (1 - churn)) for n in active), new))
            ]
            paid_active = [(begin + end) / 2 for begin, end in zip(active, current)]
            active = current
            fixed *= 1.027 ** (year - first)
        direct = gross_starts * x["unit_build_and_delivery_cost"] * learning * c.cost
        if year >= c.robotics:
            direct *= 1 - x["automation_eligible_cost_fraction"]
        support_cost = sum(paid_active) * x["annual_followup_unit_cost"] * c.cost
        receipts = (new[0] + 0.94 * new[1]) * x["us_unit_price"] * c.price
        followup = (paid_active[0] + 0.91 * paid_active[1]) * x["annual_followup_fee"] * c.price
        expenses = direct + support_cost + fixed + design + tools
        wc = 0.10 * (receipts + followup)
        delta = receipts + followup - expenses - (wc - previous_wc)
        cash += delta
        peak = max(peak, -cash)
        pv += delta / 1.12 ** (year - START)
        previous_wc = wc
        yield {
            "offer": x["offer"], "case": c.name, "calendar_year": year, "first_possible_release": first,
            "years_from_release_gate": max(0, year - first + 1),
            "us_delivered": new[0], "foreign_delivered": new[1], "total_us_delivered_through_year": sales_cumulative[0],
            "total_foreign_delivered_through_year": sales_cumulative[1],
            "us_supported_end": active[0], "foreign_supported_end": active[1],
            "gross_work_orders": gross_starts, "qualified_annual_release_cap": production_cap,
            "final_unmet_us_target_in_2036": max(0, desired[0] - sales_cumulative[0]) if year == TARGET else "",
            "qualification_and_development": round(design), "launch_tools": round(tools),
            "receipts_hardware_or_setup": round(receipts), "receipts_support_and_training": round(followup),
            "total_receipts": round(receipts + followup), "manufacture_or_delivery_expenses": round(direct),
            "total_expenses_pre_working_capital": round(expenses), "net_cash": round(delta),
            "peak_external_cash": round(peak), "npv_at_2027": round(pv),
        }


def market(offers):
    for x in offers:
        u = x["annual_us_market_ceiling"]
        f = x["annual_foreign_market_ceiling"]
        unit_margin = x["us_unit_price"] - x["unit_build_and_delivery_cost"] / x["production_yield"]
        yield {
            "offer": x["offer"], "primary_market_unit": x["unit"], "annual_us_new_unit_ceiling": u,
            "annual_foreign_new_unit_ceiling": f, "us_list_price": x["us_unit_price"],
            "us_annual_hardware_or_setup_tam": u * x["us_unit_price"],
            "other_countries_annual_hardware_or_setup_tam_at_us_list": f * x["us_unit_price"],
            "recurring_us_fee": x["annual_followup_fee"], "simple_pre_automation_per_unit_contribution": round(unit_margin, 2),
            "annual_units_to_cover_fixed_opex_before_support": ceil(x["fixed_annual_opex"] / unit_margin),
        }


def forecast():
    for ln in (e.SOURCE / "HG00-scenarios-replay.txt").read_text().splitlines():
        if not ln.strip():
            continue
        if not ln[0].isspace():
            track = ln.lower()
        else:
            label, value = ln.strip().rsplit(": ", 1)
            yield {"track": track, "endpoint": label, "probability_pct": float(value.rstrip("%"))}


def qualified_use(tracks):
    active_fields = (
        "distinct_active_as_delivered_or_accepted_us_config_total_2036",
        "approved_scope_active_flights_foot_either_2036", "active_qualifying_foot_both_2036",
        "qualified_sites_foot_both_2036", "qualified_pilots_foot_both_2036",
    )
    passive_fields = (
        "distinct_foot_capable_passive_us_config_total_2036",
        "passive_foot_either", "passive_foot_both", "passive_sites_foot_both", "passive_rated_pilots_foot_both",
    )
    inputs = (
        ("passive_only_configuration", passive_fields),
        ("powered_integrated_configuration", active_fields),
    )
    conditions = (("planned", 1.0), ("one_quarter_launch_loss", 0.75), ("half_weather_and_access", 0.5))
    for r, (config, field), (scenario, fraction) in product(tracks, inputs, conditions):
        delivered, foot_either, foot_both, site_total, pilot_total = (r[k] for k in field)
        any_foot, both, sites, pilots = (floor(n * fraction) for n in (foot_either, foot_both, site_total, pilot_total))
        yield {"case": r["case"], "configuration": config, "site_and_weather_case": scenario,
               "configuration_cumulative_us_delivered": delivered, "qualified_foot_either": any_foot,
               "qualified_foot_both": both, "distinct_sites_foot_both": sites, "rated_pilots_foot_both": pilots,
               "count_threshold_passes_if_operating_and_airframe_evidence_verified": (
                   delivered >= 20 and any_foot >= 100 and both >= 30 and sites >= 3 and pilots >= 10
               )}


def consortium():
    """Owner and club-funded site support with a transparent underwriting gap."""
    for label, sites_target, enabling_year, annual_site_dues, sponsor_share in (
        ("base_club_network", 3, 2032, 17400, 0.65),
        ("central_club_network", 6, 2031, 20500, 0.55),
        ("series_high_club_network", 16, 2029, 22800, 0.60),
    ):
        previous = 0
        for year in range(enabling_year, enabling_year + TERM):
            active = min(sites_target, ceil(sites_target * (year - enabling_year + 1) / (TARGET - enabling_year + 1)))
            additions = active - previous
            expenses = 56000 * additions + 43800 * (previous + additions / 2) + 165000
            member = annual_site_dues * (previous + additions / 2)
            pledged = (expenses - member) * sponsor_share
            yield {"case": label, "year": year, "active_sites": active, "new_sites": additions,
                   "annual_eligible_site_program_cost": round(expenses), "member_dues_or_affiliate_funding": round(member),
                   "assumed_sponsor_pledge": round(pledged), "uncovered_program_cost": round(expenses - member - pledged)}
            previous = active


def summary(financial):
    grouped = defaultdict(list)
    for r in financial:
        grouped[r["offer"], r["case"]].append(r)
    for rows in grouped.values():
        target = next(r for r in rows if r["calendar_year"] == TARGET)
        yield {**target, "ten_year_window_end": rows[-1]["calendar_year"],
               "peak_external_cash_to_end": rows[-1]["peak_external_cash"],
               "npv_to_end": rows[-1]["npv_at_2027"]}


def funding_equivalents(financial):
    grouped = defaultdict(list)
    for r in financial:
        grouped[r["offer"], r["case"]].append(r)
    for rows in grouped.values():
        final = rows[-1]
        gap = max(0, -final["npv_at_2027"])
        pv_delivered = sum(
            (r["us_delivered"] + r["foreign_delivered"]) / 1.12 ** (r["calendar_year"] - START)
            for r in rows
        )
        yield {"offer": final["offer"], "case": final["case"], "capital_gap_pv2027": gap,
               "equivalent_net_external_funding_per_new_delivery_at_pv": round(gap / pv_delivered, 2) if pv_delivered else ""}


def main():
    offers = list(data("product_assumptions.csv", {"offer", "unit"}, {"production_yield", "automation_eligible_cost_fraction"}))
    tracks = list(data("series_assumptions.csv", {"case"}))
    finances = [r for x in offers for c in CASES for r in vendor(x, c)]
    outputs = {
        "original_forecast": list(forecast()), "planform": list(e.geometry()), "equilibrium_sensitivity": list(e.equilibrium()),
        "flight_and_market_thresholds": list(qualified_use(tracks)), "addressable_market": list(market(offers)),
        "manufacturer_cash": finances, "manufacturer_summary": list(summary(finances)),
        "club_funded_program": list(consortium()), "funding_equivalents": list(funding_equivalents(finances)),
    }
    for name, rows in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv", rows)


if __name__ == "__main__":
    main()
