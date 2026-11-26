"""2036 eMTB market, manufacturer economics and service scenarios in constant dollars."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from math import ceil, floor
from pathlib import Path
import sys

import engineering as eng
from acceptance import capacity

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

START, TARGET, TERM, DISCOUNT = 2027, 2036, 10, 0.12
TOTAL_MARKET = {"base": 120_000, "central": 170_000, "series_high": 260_000}


@dataclass(frozen=True)
class Case:
    name: str
    branch: str
    approval_delay: int
    robot_release: int
    cost: float
    price: float
    demand: float


CASES = (
    Case("base", "base", 0, 2042, 1.09, 0.95, 1),
    Case("central", "central", 0, 2035, 1.0, 1.0, 1),
    Case("series_high", "high", 0, 2031, 0.92, 0.98, 1),
    Case("weak_demand_and_long_qualification", "central", 2, 2045, 1.19, 0.86, 0.54),
    Case("central_physical_automation_delayed", "central", 0, 2045, 1.04, 1.0, 1),
    Case("series_high_physical_automation_delayed", "high", 0, 2045, 1.03, 0.98, 1),
)


def read(name, names, ratios=()):
    with (HERE / name).open(newline="") as handle:
        for row in DictReader(handle):
            yield {k: v if k in names else float(v) if k in ratios else int(v) for k, v in row.items()}


def national(lines):
    group = defaultdict(list)
    for r in lines:
        group[r["case"]].append(r)
    categories = ("core", "cockpit_and_saddle", "factory_anti_lift", "selectable_or_default", "full_factory_default",
                  "no_visible_display", "no_visible_hoses", "literal_both")
    for c, records in group.items():
        for r in records:
            a = [r[k] for k in categories]
            if not (all(b <= prev for prev, b in zip(a[:4], a[1:5])) and max(a[5:7]) <= a[4]
                    and a[7] <= min(a[5:7])):
                raise ValueError("Bike cohort exceeds a containing release class")
        for k in categories:
            counts = {r["brand_independent_production_line"]: r[k] for r in records}
            passes, by_line = capacity(counts)
            total = sum(counts.values())
            yield {
                "case": c, "scope": k, "u_s_all_new_full_suspension_e_mtb_market": TOTAL_MARKET[c],
                "new_domestic_exact_deliveries_all_lines": total, "share_of_new_full_suspension_market": round(total/TOTAL_MARKET[c], 6),
                "largest_line_deliveries": by_line[0][1], "second_line_deliveries": by_line[1][1],
                "lines_with_50_or_more": sum(s >= 50 for s in counts.values()),
                "passes_delivery_threshold_if_operating_evidence_valid": passes,
            }


def budget_line(x, c):
    first = x[f"first_{c.branch}"] + c.approval_delay
    u_goal = x[f"us_target_{c.branch}"] * c.demand
    foreign_goal = x[f"ex_us_target_{c.branch}"] * c.demand
    active_us = active_elsewhere = previous_wc = baseline_cash = pv = peak = 0
    for year in range(START, first + TERM):
        acceptance_cap = gross_plant = starts = setup = design = new_us = new_foreign = 0
        office = x["annual_fixed_opex"] * c.cost
        avg_sub_us = avg_sub_abroad = 0
        if year < first:
            design = x["initial_design_and_homologation"] * c.cost / (first - START)
            office *= 0.4
        else:
            if year == first:
                setup = x["first_release_tooling"] * c.cost
            scale_period = max(4, TARGET - first + 1)
            ramp = min(1.22, ((year - first + 1) / scale_period) ** 1.1)
            if year == TARGET and first <= TARGET:
                ramp = 1
            requested_us = min(x["us_annual_tam"], round(u_goal * ramp))
            requested_foreign = min(x["ex_us_annual_tam"], round(foreign_goal * ramp))
            acceptance_cap = x["manual_accepted_joint_capacity"]
            if year >= c.robot_release:
                acceptance_cap += x["additional_automation_joint_capacity"]
            gross_plant = ceil(acceptance_cap / x["qualified_release_yield"])
            use = requested_us + requested_foreign
            if use > acceptance_cap:
                new_us = min(requested_us, round(requested_us * acceptance_cap / use))
                new_foreign = min(requested_foreign, acceptance_cap - new_us)
            else:
                new_us, new_foreign = requested_us, requested_foreign
            starts = ceil((new_us + new_foreign) / x["qualified_release_yield"])
            current_us = round(active_us * 0.89) + new_us
            current_foreign = round(active_elsewhere * 0.89) + new_foreign
            avg_sub_us = (current_us + active_us)/2 * x["service_attach_fraction"]
            avg_sub_abroad = (current_foreign + active_elsewhere)/2 * x["service_attach_fraction"]
            active_us, active_elsewhere = current_us, current_foreign
            office *= 1.025 ** (year - first)
        unit_cost = x["cogs_per_gross_start"] * c.cost
        if year >= c.robot_release:
            unit_cost *= (1 - x["robot_eligible_cogs_fraction"])
        warranty_reserve = 0.036 * (x["us_realized_vendor_revenue"] * new_us + x["ex_us_vendor_revenue"] * new_foreign)
        initial_sales = c.price * (x["us_realized_vendor_revenue"] * new_us + x["ex_us_vendor_revenue"] * new_foreign)
        continuing_sales = c.price * x["annual_opt_in_service_fee"] * (avg_sub_us + 0.91 * avg_sub_abroad)
        total_expense = unit_cost * starts + (avg_sub_us + avg_sub_abroad) * x["annual_service_direct_cost"] * c.cost + design + setup + office + warranty_reserve
        revenue = initial_sales + continuing_sales
        wc = revenue * 0.087
        cash = revenue - total_expense - (wc - previous_wc)
        previous_wc = wc
        baseline_cash += cash
        pv += cash/(1+DISCOUNT)**(year-START)
        peak = max(peak, -baseline_cash)
        yield {
            "offer": x["offer"], "case": c.name, "year": year, "possible_release_gate": first, "active_commercial_year": max(0, year-first+1),
            "new_us_delivered": new_us, "new_export_delivered": new_foreign, "active_us_stock": active_us, "active_export_stock": active_elsewhere,
            "gross_production_started": starts, "qualified_scope_workcenter_gross_capacity": gross_plant,
            "us_unmet_2036_target": max(0, round(u_goal) - new_us) if year==TARGET else "",
            "us_and_export_initial_revenue": round(initial_sales), "ongoing_service_revenue": round(continuing_sales),
            "total_vendor_revenue": round(revenue), "fixed_cash_including_design_and_tooling": round(office + design + setup),
            "production_cash_draw": round(unit_cost * starts), "additional_warranty_reserve": round(warranty_reserve),
            "cash_outlay_pre_working_capital": round(total_expense), "net_cash": round(cash),
            "cumulative_npv_at_2027": round(pv), "peak_external_cash": round(peak),
        }


def service(x, c):
    first = x["launch"] + c.approval_delay
    goal = x["us_high_2036_stock"] if c.branch=="high" else x["us_central_2036_stock"]
    goal = round(goal * (0.52 if c.branch=="base" else 1) * c.demand)
    active = [0, 0]
    cash = wc = pv = peak = 0
    for year in range(START, first + TERM):
        capex = 0
        activated = [0, 0]
        continuing_accounts = 0
        fixed = x["annual_fixed_opex"] * c.cost
        if year < first:
            fixed *= 0.38
            capex = x["initial_investment"] * c.cost/(first-START)
        else:
            u = min(x["us_addressable_stock"], round(goal * min(1.3, (year-first+1)/max(2, TARGET-first+1))))
            f = min(x["export_addressable_stock"], round(u*x["export_fraction"]))
            kept = [round(n * .92) for n in active]
            activated = [max(0, possible-current) for possible,current in zip((u,f),kept)]
            new_active = [a + k for a,k in zip(activated, kept)]
            continuing_accounts = (sum(active) + sum(new_active))/2
            active = new_active
        rec = continuing_accounts * x["yearly_service_fee"] * c.price
        initial = sum(activated) * x["setup_fee"] * c.price
        cost = (fixed + capex + (continuing_accounts*x["cash_unit_cost_per_year"] + sum(activated)*x["new_signup_cost"])*c.cost
                * (0.91 if year >= c.robot_release else 1))
        prior, wc = wc, (rec + initial)*0.073
        cf = rec + initial - cost - (wc - prior)
        cash += cf
        peak = max(peak, -cash)
        pv += cf/(1+DISCOUNT)**(year-START)
        yield {
            "offer": x["offer"], "case": c.name, "year": year, "possible_release_gate": first, "active_commercial_year": max(0, year-first+1),
            "us_active_accounts": active[0], "export_active_accounts": active[1],
            "revenue": round(rec + initial), "outlay_pre_working_capital": round(cost),
            "net_cash": round(cf), "cumulative_npv_at_2027": round(pv), "peak_external_cash": round(peak),
        }


def summarize(rows):
    group = defaultdict(list)
    for r in rows:
        group[r["offer"], r["case"]].append(r)
    for scenario in group.values():
        target = next(r for r in scenario if r["year"]==TARGET)
        yield {**target, "ten_commercial_year_npv_2027": scenario[-1]["cumulative_npv_at_2027"], "ten_year_peak_external_cash": scenario[-1]["peak_external_cash"]}


def market_product(products):
    for x in products:
        yield {
            "offer": x["offer"], "annual_us_units_estimate": x["us_annual_tam"], "annual_ex_us_units_estimate": x["ex_us_annual_tam"],
            "u_s_retail_annual_list_price_tam": x["us_retail_list"]*x["us_annual_tam"],
            "u_s_vendor_annual_realized_tam": x["us_realized_vendor_revenue"]*x["us_annual_tam"],
            "u_s_vendor_margin_after_yield_and_warranty_before_fixed": round(
                x["us_realized_vendor_revenue"]*0.964 - x["cogs_per_gross_start"]/x["qualified_release_yield"], 2),
        }


def market_service(offers):
    for x in offers:
        yield {
            "offer": x["offer"], "account_unit": x["unit"], "domestic_stock": x["us_addressable_stock"],
            "non_us_stock": x["export_addressable_stock"],
            "u_s_recurring_annual_ceiling": x["yearly_service_fee"]*x["us_addressable_stock"],
            "global_recurring_annual_ceiling": x["yearly_service_fee"]*(x["us_addressable_stock"]+x["export_addressable_stock"]),
        }


def sizing_series(national_rows, products):
    cohort = next(r for r in national_rows if r["case"] == "series_high" and r["scope"] == "literal_both")
    spec = next(r for r in products if r["offer"] == "literal_series_bike")
    for rate in (0.87, 0.92, 0.97):
        units = cohort["new_domestic_exact_deliveries_all_lines"]
        yield {
            "illustrative_u_s_series_high_deliveries": units, "credible_lines_min_50_in_case": cohort["lines_with_50_or_more"],
            "assumed_factory_acceptance_yield": rate, "required_gross_factory_starts": ceil(units/rate),
            "retail_value_at_reference_list": units*spec["us_retail_list"],
            "avoid_adding_brand_figures_to_national": True,
        }


def substitute_supply(lines):
    eligible = [r for r in lines if r["case"] == "series_high"]
    ranked = sorted(eligible, key=lambda r: r["literal_both"], reverse=True)
    planned = sum(r["literal_both"] for r in ranked)
    for cut, trim in (("planned_production", 0), ("loss_of_one_major_released_line", 1), ("loss_of_two_major_lines", 2)):
        kept = {r["brand_independent_production_line"]: r["literal_both"] for r in ranked[trim:]}
        passes, _ = capacity(kept)
        yield {"series_stress": cut, "qualifying_lines": len(kept), "annual_us_units": sum(kept.values()),
               "units_below_full_series_target": planned - sum(kept.values()), "still_clears_original_market_floor": passes}


def main():
    products = list(read("product_assumptions.csv", {"offer", "architecture"}, {"service_attach_fraction", "qualified_release_yield", "robot_eligible_cogs_fraction"}))
    services = list(read("service_assumptions.csv", {"offer", "unit"}, {"export_fraction"}))
    national_inputs = list(read("national_line_assumptions.csv", {"case", "brand_independent_production_line"}))
    market = list(national(national_inputs))
    unit_cash = [r for x in products for c in CASES for r in budget_line(x, c)]
    serv_cash = [r for x in services for c in CASES for r in service(x, c)]
    archive = {
        "original_forecast": list(eng.forecast()), "climb_energy": list(eng.climb()), "axle_geometry": list(eng.axle()),
        "national_adoption": market, "series_high_production": list(sizing_series(market, products)),
        "series_high_supplier_loss": list(substitute_supply(national_inputs)),
        "product_market": list(market_product(products)), "product_cash": unit_cash, "product_summary": list(summarize(unit_cash)),
        "service_market": list(market_service(services)), "service_cash": serv_cash, "service_summary": list(summarize(serv_cash)),
    }
    for name, rows in archive.items():
        write_rows(HERE/"projections"/f"{name}.csv", rows)


if __name__ == "__main__":
    main()
