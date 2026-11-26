"""Replay E-099 capital, commissioning, energy sales and alternative portfolios."""

import argparse
import json
from math import isclose
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def portfolio_rows(cfg, label, offer, case_name, case):
    term = cfg["term"]
    delay = cfg["physical_delay"]
    applies_delay = case_name.endswith("robotics_delay")
    depicted = case_name.startswith("depicted")
    plan = "depicted" if depicted else "central"
    start = term["first_year"]
    years = list(range(start, start + term["years"]))
    active_delay = [applies_delay and (
        delay["first_affected_year"] <= y < delay["first_affected_year"] + delay["years"]
    ) for y in years]
    planned = offer[f"{plan}_additions_dc_gw"]
    builds = [
        gw * case["capacity_scale"] * (delay["retained_build_capacity"] if affected else 1)
        for gw, affected in zip(planned, active_delay, strict=True)
    ]
    purchased = [twh * case["capacity_scale"] for twh in offer[f"{plan}_purchased_twh"]]
    all_capex = [
        gw * 1e9 * offer["build_cost_per_w_dc"] * case["capex"] * (
            1 + delay["additional_capex_fraction_for_affected_installations"] if affected else 1
        ) for gw, affected in zip(builds, active_delay, strict=True)
    ]
    prepay = term["precommissioning_capex_fraction"]
    initial = offer["first_development_cost"] * case["capex"] + prepay * all_capex[0]
    investment = cash_deficit = initial
    cash = npv = -initial
    cumulative_gw = 0
    sales_price = offer["energy_price_per_mwh"] * case["price"]
    purchase_price = offer["purchase_cost_per_mwh"] * case["purchased_energy_cost"]
    for i, (year, build, bought) in enumerate(zip(years, builds, purchased, strict=True)):
        fast_schedule = case_name == "depicted_high" and label == "compact"
        rate_cap = offer["depicted_peak_construction_gw_per_year"]
        # The last compact tranche finishes before the fourth quarter at the mature rate.
        q4_current = min(build, rate_cap * 0.75) if fast_schedule and year == cfg["target_year"] else build * 0.75
        q4_nameplate = cumulative_gw + q4_current
        average_new = build * (1 - build / (2 * rate_cap)) if fast_schedule and year == cfg["target_year"] else build / 2
        average_gw = cumulative_gw + average_new
        cumulative_gw += build
        gross_twh = average_gw / offer["inverter_loading"] * offer["capacity_factor_ac"] * term["year_hours"] / 1000
        net_twh = gross_twh * (1 - offer["delivery_loss"]) * (1 - offer["curtailment"]) * case["energy"]
        sold_twh = net_twh + bought
        revenue = sold_twh * sales_price * 1e6
        operation = (offer["fixed_cash_opex"] + average_gw * 1e6 * offer["variable_cash_opex_per_kw_dc_year"]) * case["opex"]
        power_purchase = bought * purchase_price * 1e6
        next_prepay = prepay * all_capex[i + 1] if i + 1 < len(years) else 0
        capex = all_capex[i] * (1 - prepay) + next_prepay
        investment += capex
        cash_flow = revenue - operation - power_purchase - capex
        cash += cash_flow
        npv += cash_flow / (1 + term["discount_rate"]) ** (i + 1)
        cash_deficit = max(cash_deficit, -cash)
        yield {
            "offer": label, "case": case_name, "calendar_year": year,
            "added_gw_dc": round(build, 4), "q4_entry_gw_dc": round(q4_nameplate, 4),
            "year_end_gw_dc": round(cumulative_gw, 4), "owned_solar_net_twh": round(net_twh, 4),
            "purchased_delivered_twh": round(bought, 4), "total_sold_twh": round(sold_twh, 4),
            "revenue": round(revenue), "cash_opex": round(operation), "power_procurement_cost": round(power_purchase),
            "in_year_capex": round(capex), "cumulative_development_and_capex": round(investment),
            "cash_flow_before_tax_and_debt": round(cash_flow), "cumulative_net_cash": round(cash),
            "max_year_end_funding_gap": round(cash_deficit), "discounted_net_cash_incl_setup": round(npv),
        }


def capital_price_floor(term, offer, case, capacity):
    """Illustrative flat break-even steady service with first-year output held constant."""
    life = term["pv_economic_life"]
    rate = term["discount_rate"]
    crf = rate / (1 - (1 + rate) ** -life)
    installed = capacity * 1e9 * offer["build_cost_per_w_dc"] * case["capex"]
    annual_expense = (capacity * 1e6 * offer["variable_cash_opex_per_kw_dc_year"] + offer["fixed_cash_opex"]) * case["opex"]
    solar = capacity / offer["inverter_loading"] * term["year_hours"] * offer["capacity_factor_ac"] * 1000
    gross_to_net = (1 - offer["delivery_loss"]) * (1 - offer["curtailment"]) * case["energy"]
    return (installed * crf + annual_expense) / (solar * gross_to_net)


def summarize(cfg, groups):
    term = cfg["term"]
    projection_years = term["years"]
    geometry = cfg["compact"]
    high_target = geometry["literal_target_gw_dc"]
    acres = high_target * 1000 / geometry["site_density_mw_dc_per_acre"]
    footprint = acres / 640 + geometry["campus_square_miles"]
    modules = high_target * 1e9 / geometry["module_w"]
    rate = cfg["offers"]["compact"]["depicted_peak_construction_gw_per_year"]
    peak_modules_per_day = rate * 1e9 / geometry["module_w"] / geometry["field_workdays"]
    peak_staff = peak_modules_per_day * geometry["field_workdays"] * geometry["staffed_minutes_per_module"] / (
        60 * geometry["work_hours_per_fte"]
    )
    lines = [
        "# E-099 delivery and ten-year projections", "",
        f"The {high_target} GW-DC high geometry needs {acres:,.0f} site acres and covers about "
        f"{footprint:,.0f} square miles including campuses under the stated density.",
        f"At {geometry['module_w']} W per module, output needs {modules / 1e6:.1f}m modules. "
        f"Peak rate needs {peak_modules_per_day:,.0f} units per workday or {peak_staff:,.0f} "
        "annual staffed handling, placement and inspection equivalents under the stated allowance.",
        "",
        "| Offer | Case | By Q4 2036 / Y10 nameplate, GW-DC | 2036 / Y10 sold TWh | Y10 revenue / operating and purchase cost, $bn | Total capex with setup, $bn | Peak funding / NPV, $bn | Steady PV floor, $/MWh |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for (label, name), group in groups.items():
        target = next(row for row in group if row["calendar_year"] == cfg["target_year"])
        last = group[-1]
        pv_floor = capital_price_floor(term, cfg["offers"][label], cfg["cases"][name], last["year_end_gw_dc"])
        cost = last["cash_opex"] + last["power_procurement_cost"]
        lines.append(
            f"| {label} | {name} | {target['q4_entry_gw_dc']:.2f} / {last['year_end_gw_dc']:.2f} | "
            f"{target['total_sold_twh']:.1f} / {last['total_sold_twh']:.1f} | {last['revenue'] / 1e9:.2f} / "
            f"{cost / 1e9:.2f} | {last['cumulative_development_and_capex'] / 1e9:.2f} | "
            f"{last['max_year_end_funding_gap'] / 1e9:.2f} / {last['discounted_net_cash_incl_setup'] / 1e9:.2f} | {pv_floor:.1f} |"
        )
    lines.extend([
        "",
        f"Cash NPV ends in year {projection_years}. The flat per-MWh floor charges the "
        f"{term['pv_economic_life']}-year PV capital recovery and plant operations only.",
    ])

    extension_years = term["continuation_sensitivity_years"]
    discount = term["discount_rate"]
    extension_factor = sum((1 + discount) ** -(projection_years + year) for year in range(1, extension_years + 1))
    lines.extend(["", f"Illustrative {extension_years}-year continuation at year-ten delivered energy, "
                  "prices and operating costs, with no additional expansion capex:"])
    for label in cfg["offers"]:
        last = groups[label, "depicted_high"][-1]
        annual_margin = last["revenue"] - last["cash_opex"] - last["power_procurement_cost"]
        extended = last["discounted_net_cash_incl_setup"] + extension_factor * annual_margin
        lines.append(f"- {label} depicted extended NPV at {discount:.0%} is {extended / 1e9:.2f} billion dollars.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    groups = {
        (label, name): list(portfolio_rows(cfg, label, offer, name, case))
        for label, offer in cfg["offers"].items()
        for name, case in cfg["cases"].items()
    }
    index = cfg["target_year"] - cfg["term"]["first_year"]
    high = {name: groups[name, "depicted_high"][index] for name in cfg["offers"]}
    geometry = cfg["compact"]
    area = (high["compact"]["q4_entry_gw_dc"] * 1000 / geometry["site_density_mw_dc_per_acre"] / 640
            + geometry["campus_square_miles"])
    if not area <= geometry["literal_area_square_miles"] <= geometry["source_area_square_miles"]:
        raise ValueError("The compact depiction misses the modeled footprint limits.")
    if high["compact"]["q4_entry_gw_dc"] < geometry["literal_target_gw_dc"]:
        raise ValueError("The compact schedule misses the literal high threshold.")
    regional = cfg["offers"]["distributed"]
    site_capacity = regional["depicted_q4_gw_dc_by_site"]
    distributed_total = high["distributed"]["q4_entry_gw_dc"]
    site_floor = 0.05 * geometry["minimum_source_gw_dc"]
    if (distributed_total < geometry["minimum_source_gw_dc"]
            or not isclose(sum(site_capacity), distributed_total)
            or len(site_capacity) != regional["qualifying_site_count"]
            or sum(gw >= site_floor for gw in site_capacity) < 4):
        raise ValueError("The distributed schedule misses the aggregate or site threshold.")
    diverse = high["diversified_energy"]
    if diverse["total_sold_twh"] < 375 or diverse["q4_entry_gw_dc"] < 25:
        raise ValueError("The diversified energy schedule misses the functional alternative.")
    write_rows(args.output / "annual.csv", [row for group in groups.values() for row in group])
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
