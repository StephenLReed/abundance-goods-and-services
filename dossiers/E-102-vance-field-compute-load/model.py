"""Replay E-102 qualifying capacity, equivalent work and discounted campus cash."""

import argparse
import json
from math import ceil, isclose
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def finance(cfg, label, variant, offer, case):
    term = cfg["term"]
    physics = cfg["physics"]
    delay = cfg["robotics_delay"]
    exp = cfg["expense"]
    high = variant.startswith("depicted")
    timely = variant == "depicted_high"
    phase_plan = offer["depicted_sites" if high else "central_sites"]
    years = list(range(term["first_year"], term["first_year"] + term["years"]))
    limited = [variant.endswith("robotics_delay") and delay["first_year"] <= y < delay["first_year"] + delay["years"] for y in years]
    sites = [
        round(n * case["site_scale"] * (delay["throughput"] if affected else 1))
        for n, affected in zip(phase_plan, limited, strict=True)
    ]
    it_kw = offer["site_gw"] * 1e6 / offer["pue"]
    unit_kw = physics["rack_kw"] / physics["accelerators_per_rack"]
    accelerators = it_kw * physics["accelerated_it_fraction"] / unit_kw
    construction = [
        n * it_kw * 1000 * offer["construction_per_it_w"] * case["capex_factor"] * (1 + delay["construction_surcharge"] if affected else 1)
        for n, affected in zip(sites, limited, strict=True)
    ]
    draw = case["draw"]
    work_per_device = 1.0
    if label == "efficient_service":
        if high:
            draw = offer["depicted_facility_draw_fraction"]
        gain = offer["depicted_work_per_facility_joule"] if high else offer["central_work_per_facility_joule"]
        work_per_device = gain * offer["pue"] / physics["reference_pue"]
    prepay = term["campus_precommitment"]
    setup = offer["setup"] * case["capex_factor"] + prepay * construction[0]
    cash = npv = -setup
    peak = investment = setup
    active = working_capital = 0
    life = physics["refresh_years"]
    for i, (year, added) in enumerate(zip(years, sites, strict=True)):
        closing_window = year == physics["target_year"] and timely
        prior = active
        q4_sites = prior + (added if closing_window else int(added * 0.75))
        active += added
        average = prior + added * (0.625 if closing_window else 0.5)
        grid_mwh = average * offer["site_gw"] * 1000 * term["year_hours"] * draw
        billable = average * accelerators * term["year_hours"] * case["billable"] * work_per_device
        revenue = billable * offer["realized_price_per_billable_hour"] * case["price_factor"]
        supply = grid_mwh * offer["electricity_per_mwh"] * case["power_price_factor"]
        supply += average * offer["site_gw"] * 1e6 * exp["contract_kw_month_per_peak_kw"] * 12
        other = average * offer["fixed_opex_per_active_campus"] + billable * offer["network_and_metered_opex_per_billable_hour"]
        hosting = (1 - prepay) * construction[i] + (prepay * construction[i + 1] if i + 1 < len(years) else 0)
        replacements = sum(sites[j] for j in range(i - life, -1, -life))
        hardware_cost = case["hardware_factor"] * (1 - exp["technology_cost_decline_per_year"])**i
        rack_cost = accelerators * offer["hardware_cost"] * (1 + offer["server_and_fabric_uplift"])
        general_it = it_kw * 1000 * (1 - physics["accelerated_it_fraction"]) * offer["nonaccelerated_it_capex_per_w"]
        first_fill = added * (rack_cost + general_it) * hardware_cost
        refresh = replacements * (rack_cost + general_it) * hardware_cost
        capex = hosting + first_fill + refresh
        delta_work = revenue * exp["working_capital_fraction"] - working_capital
        working_capital += delta_work
        cash_flow = revenue - supply - other - capex - delta_work
        cash += cash_flow
        npv += cash_flow / (1 + term["discount_rate"]) ** (i + 1)
        peak = max(peak, -cash)
        investment += capex
        q4_gw = q4_sites * offer["site_gw"]
        yield {
            "offer": label, "case": variant, "calendar_year": year, "new_campuses": added,
            "q4_campuses": q4_sites, "year_end_campuses": active, "q4_facility_gw": q4_gw, "q4_it_gw": round(q4_gw / offer["pue"], 4),
            "q4_average_facility_gw": round(q4_gw * draw, 4),
            "q4_energy_twh": round(q4_gw * draw * physics["observed_window_hours"] / 1000, 4),
            "full_year_facility_twh": round(grid_mwh / 1e6, 4), "billed_reference_accelerator_hours": round(billable),
            "revenue": round(revenue), "power_and_capacity_cost": round(supply), "other_opex": round(other), "facility_capex": round(hosting),
            "hardware_first_fill_capex": round(first_fill), "hardware_refresh_capex": round(refresh),
            "cumulative_capex_incl_setup": round(investment), "cash_flow": round(cash_flow),
            "npv_including_setup": round(npv), "peak_cash_deficit": round(peak),
        }


def summarize(cfg, groups):
    spec = cfg["physics"]
    target_gw = 70
    it = target_gw / spec["reference_pue"]
    devices = it * 1e6 * spec["accelerated_it_fraction"] * spec["accelerators_per_rack"] / spec["rack_kw"]
    reserve = target_gw * (1 + spec["nominal_capacity_reserve"])
    per_transformer = spec["standard_transformer_mva"] * spec["power_factor"] * spec["max_bank_fraction"]
    transformers = (ceil(1000 / per_transformer) + 1) * target_gw
    efficient = cfg["offers"]["efficient_service"]
    draw = efficient["depicted_facility_draw_fraction"] * 30
    lines = [
        "# E-102 metered boundary and ten-year projections", "",
        f"At {spec['reference_pue']:.2f} PUE, 70 GW facility represents {it:.2f} GW IT. "
        f"Seventy GW IT requires {70 * spec['reference_pue']:.2f} GW facility. A stipulated 15% reserve requires "
        f"{reserve:.2f} GW deliverable supply for the literal facility fleet.",
        f"Illustrative first fill is {devices / 1e6:.2f}m accelerator-equivalents. "
        f"The specified transformer design uses {transformers} bank units before upstream and spare reserves.",
        f"At an efficient {draw:.1f} GW actual draw, equivalence to a 52.5 GW reference average "
        f"requires {52.5 / draw:.3f} times the reference's independently measured work per joule.", "",
        "| Offer | Case | Q4 campus count / facility GW | Q4 mean draw / energy | Y10 revenue / costs, $bn | Capex / peak funding / NPV, $bn |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for (offer, case), rows in groups.items():
        at_target = next(row for row in rows if row["calendar_year"] == spec["target_year"])
        last = rows[-1]
        costs = last["power_and_capacity_cost"] + last["other_opex"]
        lines.append(f"| {offer} | {case} | {at_target['q4_campuses']} / {at_target['q4_facility_gw']:.0f} | "
                     f"{at_target['q4_average_facility_gw']:.2f} GW / {at_target['q4_energy_twh']:.2f} TWh | "
                     f"{last['revenue'] / 1e9:.2f} / {costs / 1e9:.2f} | {last['cumulative_capex_incl_setup'] / 1e9:.2f} / "
                     f"{last['peak_cash_deficit'] / 1e9:.2f} / {last['npv_including_setup'] / 1e9:.2f} |")
    return "\n".join(lines) + "\n"


def validate_high(cfg, groups):
    physics = cfg["physics"]
    index = physics["target_year"] - cfg["term"]["first_year"]
    for offer in ("compact", "distributed"):
        freeze = groups[offer, "depicted_high"][index]
        if freeze["q4_campuses"] < 70 or freeze["q4_facility_gw"] < 70 or freeze["q4_average_facility_gw"] < 52.5:
            raise ValueError("The modeled literal campus and use gates are not met.")
    regions = cfg["distributed_campuses_by_region"]
    if sum(regions) != 70 or sum(n >= 7 for n in regions) < 2:
        raise ValueError("Distributed site assumptions miss the measured regional gate.")
    if not isclose(sum(cfg["funded_high_compact_supply_gw"].values()), 70 * (1 + physics["nominal_capacity_reserve"])):
        raise ValueError("The contracted high case lacks its assumed simultaneous power reserve.")
    staged = groups["compact_staged", "depicted_high"][index]
    if not 5 <= staged["q4_facility_gw"] <= 30 or staged["q4_campuses"] < 5:
        raise ValueError("The staged option misses its count or capacity boundary.")
    efficient = groups["efficient_service", "depicted_high"][index]
    gain = cfg["offers"]["efficient_service"]["depicted_work_per_facility_joule"]
    if efficient["q4_facility_gw"] > 30 or efficient["q4_average_facility_gw"] * gain < 52.5:
        raise ValueError("The stipulated work equivalence misses the cap or benchmark.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    groups = {
        (label, variant): list(finance(cfg, label, variant, offer, case))
        for label, offer in cfg["offers"].items()
        for variant, case in cfg["cases"].items()
    }
    validate_high(cfg, groups)
    write_rows(args.output / "annual.csv", [row for rows in groups.values() for row in rows])
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
