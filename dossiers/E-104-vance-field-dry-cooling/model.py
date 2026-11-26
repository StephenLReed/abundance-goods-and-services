"""Replay E-104 station weather, customer operating expense and supplier cash."""

import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from math import ceil
from pathlib import Path
from statistics import mean
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


REPORT = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance")


def frozen_weather(snapshot, config):
    script = snapshot / config["script"]
    if sha256(script.read_bytes()).hexdigest() != config["sha256"]:
        raise ValueError("Frozen weather reader hash mismatch.")
    inputs = snapshot / "sources" / "vance-field-dry-cooling"
    files = sorted(inputs.glob("VD01-NOAA-Midland-*"))
    signature = "\n".join(f"{p.name} {sha256(p.read_bytes()).hexdigest()}" for p in files)
    if len(files) != 10 or sha256(signature.encode()).hexdigest() != config["station_inputs_sha256"]:
        raise ValueError("Frozen NOAA observation hashes do not match.")
    spec = spec_from_file_location("frozen_thermal", script)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    observations = module.read_noaa()
    if len(observations) != 78659:
        raise ValueError("Frozen NOAA observation count mismatch.")
    return module, observations


def cooling_replay(native, observations, name, offer, spec, shift):
    fractions = []
    summer = []
    for hour, dry_bulb, _ in observations:
        ambient = dry_bulb + shift
        warm = native.trim_fraction(ambient, offer["warm_supply_c"], spec["approach_k"], spec["loop_rise_k"])
        cold = native.trim_fraction(ambient, offer["cool_supply_c"], spec["approach_k"], spec["loop_rise_k"])
        fraction = warm * offer["warm_fraction"] + cold * (1 - offer["warm_fraction"])
        fractions.append(fraction)
        if 6 <= hour.month <= 9:
            summer.append(fraction)
    peak = max(fractions)
    thermal = mean(fractions) * 8760
    wet = offer["wet_share_of_trim"]
    electric = thermal * (1 - wet) / offer["cop"] if offer["cop"] else 0
    peak_electric = 1000 * peak * (1 - wet) / offer["summer_design_cop"] if offer["summer_design_cop"] else 0
    peak_compatible_heat_mw = 1000 / (1 + peak_electric / 1000)
    makeup_million_l = thermal * wet * (3.6 / spec["water_mj_per_l"]
          ) * spec["cycles_of_concentration"] / (spec["cycles_of_concentration"] - 1)
    elec_cost = electric * 1000 * spec["electric_rate_per_mwh"]
    water_cost = makeup_million_l * 1000 * spec["water_price_per_thousand_l"]
    return {
        "offer": name, "temperature_shift_k": shift,
        "usable_observations": len(fractions), "summer_hours": len(summer), "unmet_without_trim_hours": sum(value > 0 for value in fractions),
        "thermal_trim_gwh_per_year_per_gw_heat": round(thermal, 4),
        "summer_trim_heat_share": round(mean(summer), 6), "peak_thermal_trim_mw": round(peak * 1000, 4),
        "trim_electric_gwh_per_year": round(electric, 4), "peak_trim_electric_mw": round(peak_electric, 4),
        "max_base_heat_within_1gw_meter_mw": round(peak_compatible_heat_mw, 4),
        "evaporative_makeup_million_l_year": round(makeup_million_l, 4),
        "owner_trim_electric_plus_water_cost": round(elec_cost + water_cost),
    }


def supplier(cfg, name, case_name, offer, case):
    term = cfg["term"]
    delay = cfg["robotics_delay"]
    high = case_name.startswith("depicted")
    plan = offer["depicted_installations" if high else "central_installations"]
    cash = npv = -offer["setup"] * case["cost"]
    peak = -cash
    active = prior_work = 0
    for i, planned in enumerate(plan):
        year = term["first_year"] + i
        affected = case_name.endswith("robotics_delay") and delay["first_year"] <= year < delay["first_year"] + delay["years"]
        n = round(planned * case["volume_scale"] * (delay["throughput"] if affected else 1))
        summer_start = active + n * 5 // 12
        support = (active + n / 2) * case["service_penetration"]
        active += n
        fees = (n * offer["installed_price"] + support * offer["maintenance_fee"]) * case["price"]
        delivery = offer["delivery_cost"] * n * (1 + delay["overhead"] if affected else 1) * case["cost"]
        operation = (offer["first_year_fixed_overhead"] * (1 + offer["annual_fixed_growth"])**i
                     + support * offer["maintenance_cost"]) * case["cost"]
        work = fees * term["working_capital_fraction"]
        investment = fees * 0.008
        after_cost = fees - delivery - operation - investment - (work - prior_work)
        prior_work = work
        cash += after_cost
        npv += after_cost / (1 + term["discount_rate"])**(i + 1)
        peak = max(peak, -cash)
        yield {
            "offer": name, "case": case_name, "calendar_year": year, "new_installed": n,
            "installed_by_june": summer_start, "installed_end": active, "revenue": round(fees),
            "delivery_cost": round(delivery), "operating_cost": round(operation), "tooling_capex": round(investment),
            "cash_flow": round(after_cost), "peak_financing_gap": round(peak), "npv_including_setup": round(npv),
        }


def summary(cfg, cooling, finance, june_sites):
    lines = [
        "# E-104 summer thermal replay and ten-year projections", "",
        f"The depicted schedule needs all {june_sites} campuses commissioned by June 2036.",
        "Trim values are per continuous 1 GW of base heat at a common weather station.", "",
        "| Offer | Temperature shift | Annual trim thermal / electric, GWh | Peak trim thermal / electric, MW | Annual makeup, million L | Owner trim cost, $m |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in cooling:
        lines.append(f"| {row['offer']} | {row['temperature_shift_k']:+g} K | "
                     f"{row['thermal_trim_gwh_per_year_per_gw_heat']:.1f} / {row['trim_electric_gwh_per_year']:.1f} | "
                     f"{row['peak_thermal_trim_mw']:.1f} / {row['peak_trim_electric_mw']:.1f} | "
                     f"{row['evaporative_makeup_million_l_year']:.1f} | "
                     f"{row['owner_trim_electric_plus_water_cost'] / 1e6:.2f} |")
    lines.extend([
        "",
        "| Offer | Case | 2036 by June / end | Y10 revenue / delivery + operating, $bn | Peak funding / NPV, $bn |",
        "|---|---|---:|---:|---:|",
    ])
    for (name, case), rows in finance.items():
        target = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        last = rows[-1]
        cost = last["delivery_cost"] + last["operating_cost"]
        lines.append(f"| {name} | {case} | {target['installed_by_june']} / {target['installed_end']} | "
                     f"{last['revenue']/1e9:.2f} / {cost/1e9:.2f} | "
                     f"{last['peak_financing_gap']/1e9:.2f} / {last['npv_including_setup']/1e9:.2f} |")
    return "\n".join(lines) + "\n"


def june_timing(cfg):
    campus = HERE.parent / "E-102-vance-field-compute-load" / "assumptions.json"
    upstream = json.loads(campus.read_text())
    timeline = list(upstream["offers"]["compact"]["depicted_sites"])
    target = cfg["target_year"] - upstream["term"]["first_year"]
    timing = cfg["fleet_timing"]
    moved = timing["sites_moved_from_2036_into_2033_35"]
    earlier = range(target - moved, target)
    for i in earlier:
        timeline[i] += 1
    remaining = timeline[target] - moved
    if remaining != timing["revised_target_year_sites_by_june"] or remaining > timing["revised_peak_annual_campus_rate"] * 5 / 12:
        raise ValueError("The revised June deadline exceeds the assumed campus commissioning rate.")
    if max(timeline[:target]) > timing["revised_peak_annual_campus_rate"]:
        raise ValueError("An earlier phase exceeds the revised mature campus rate.")
    return sum(timeline[:target]) + remaining


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Frozen technical report snapshot.")
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    weather = cfg["weather"]
    observations = frozen_weather(args.source or REPORT / weather["checkpoint"], weather)
    cooling = [
        cooling_replay(*observations, name, offer, weather, shift)
        for name, offer in cfg["offers"].items() for shift in (0, weather["climate_stress_k"])
    ]
    for row in cooling:
        allowed = cfg["offers"][row["offer"]]["thermal_trim_capacity_gw"] * 1000
        if row["peak_thermal_trim_mw"] > allowed:
            raise ValueError(f"{row['offer']} exceeds its thermal trim allowance on the pinned trace.")
    june_sites = june_timing(cfg)
    national = cfg["national"]
    if june_sites != national["no_tower_june_west_texas"]["depicted_high"] or june_sites < 70:
        raise ValueError("The June plan misses the depicted 70-site objective.")
    groups = {
        (name, case): list(supplier(cfg, name, case, offer, modifiers))
        for name, offer in cfg["offers"].items() for case, modifiers in cfg["cases"].items()
    }
    for name, offer in cfg["offers"].items():
        row = next(r for r in groups[name, "depicted_high"] if r["calendar_year"] == cfg["target_year"])
        market = national["hybrid_june_west_texas"]["comparator_high"] if name == "hybrid" else june_sites
        if row["installed_by_june"] < ceil(market * offer["series_share"]):
            raise ValueError(f"{name} supply is too small for its high market share.")
    write_rows(args.output / "thermal.csv", cooling)
    write_rows(args.output / "annual.csv", [r for rows in groups.values() for r in rows])
    (args.output / "summary.md").write_text(summary(cfg, cooling, groups, june_sites))


if __name__ == "__main__":
    main()
