"""Replay E-100 frozen hourly dispatch and ten-year load-delivery cash."""

import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from math import isclose
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


DEFAULT_REPORT = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance")


def load_dispatch(snapshot, reference):
    script = snapshot / reference["script"]
    for name in ("script", "weather"):
        actual = sha256((snapshot / reference[name]).read_bytes()).hexdigest()
        if actual != reference[name + "_sha256"]:
            raise ValueError(f"Frozen {name} hash mismatch.")
    spec = spec_from_file_location("frozen_dispatch", script)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def dispatch_case(native, cfg, label, spec):
    solar = list(native.solar(spec["pv_gw_dc"], cfg["inverter_loading"], cfg["pv_delivery_loss"], spec["yield_multiplier"]))
    if len(solar) != 78888:
        raise ValueError("Unexpected weather horizon.")
    period = spec.get("firm_outage")
    generation = [
        (stamp, pv + spec["backup_gw"] - (period[2] if period and period[0] <= stamp < period[1] else 0))
        for stamp, pv in solar
    ]
    target = spec["load_gw"]
    increments = list(native.net_increments(generation, target, spec["rte"], spec["charge_gw"], spec["discharge_gw"]))
    minimum = native.minimum_energy(increments)
    opening, _, unmet, missing_hours, longest, spill, *_ = native.audit(increments, spec["battery_gwh"], spec["rte"])
    at = opening
    worst_quarter = {}
    for (stamp, _), (change, prior_unmet, _) in zip(generation, increments, strict=True):
        next_state = at + change
        if stamp[4:8] >= "1003":
            worst_quarter[stamp[:4]] = worst_quarter.get(stamp[:4], 0) + int(prior_unmet + max(0, -next_state) > 1e-8)
        at = min(spec["battery_gwh"], max(0, next_state))
    return {
        "case": label, "demand_gw": target, "pv_gw_dc": spec["pv_gw_dc"], "pv_yield_multiplier": spec["yield_multiplier"],
        "contracted_backup_gw": spec["backup_gw"], "usable_storage_twh": spec["battery_gwh"] / 1000,
        "minimum_ideal_cyclic_storage_twh": "" if minimum is None else round(minimum / 1000, 4),
        "opening_energy_twh": round(opening / 1000, 4),
        "unserved_energy_twh": round(unmet / 1000, 6), "unserved_hours": missing_hours, "longest_unserved_run": longest,
        "worst_final_90_day_unserved_hours": max(worst_quarter.values()),
        "curtailed_twh": round(spill / 1000, 5), "served_fraction": round(1 - unmet / (target * len(solar)), 9),
    }


def capital(spec):
    pv = spec["pv_gw_dc"] * 1e9 * spec["pv_budget_per_w"]
    storage = spec["battery_gwh"] * 1e6 * spec["energy_per_kwh"]
    converter = max(spec["charge_gw"], spec["discharge_gw"]) * 1e6 * spec["bidirectional_converter_per_kw"]
    wires = spec["load_gw"] * 1e6 * spec["wires_and_controls_per_kw_load"]
    return pv + storage + converter + wires, storage + converter


def finance(cfg, label, variant, o, case, delivered):
    term = cfg["term"]
    base = variant == "base"
    high = variant.startswith("depicted")
    planned = o["load_gw"] if high else o["base_final_gw"] if base else o["central_final_gw"]
    years = list(range(term["first_year"], term["first_year"] + term["years"]))
    delay = cfg["robotics_delay"]
    affected = [variant.endswith("robotics_delay") and delay["first_year"] <= year < delay["first_year"] + delay["years"] for year in years]
    cost, storage_cost = capital(o)
    volumes = [
        factor * planned * case["installed_scale"] * (delay["throughput"] if limited else 1)
        for factor, limited in zip(cfg["ramp"], affected, strict=True)
    ]
    build_cost = [
        size / o["load_gw"] * cost * case["capex"] * (1 + delay["unit_capex_overhead"] if limited else 1)
        for size, limited in zip(volumes, affected, strict=True)
    ]
    prep = term["prepay_fraction"]
    initial = o["early_fixed_cost"] * case["capex"] + prep * build_cost[0]
    discount = term["discount_rate"]
    customer_rate = case["energy_price"] * o["realized_price_per_mwh"]
    backup_rate = o["backup_price_per_mwh"] * case["contract_cost"]
    expenses = cfg["expense"]
    total_built = cumulative_storage = working_capital = 0
    total_capex = peak = initial
    npv = cash = -initial
    for i, (year, gw) in enumerate(zip(years, volumes, strict=True)):
        # A final 2036 completion has to leave 90 days for observed delivery.
        share_before_q4 = 1.0 if year == cfg["target_year"] and variant == "depicted_high" else 0.75
        q4_capacity = total_built + gw * share_before_q4
        average = total_built + gw / 2
        if year == cfg["target_year"] and variant == "depicted_high":
            average = total_built + 0.625 * gw
        total_built += gw
        cumulative_storage += storage_cost * (build_cost[i] / cost)
        contract_mwh = average * term["annual_hours"] * 1000 * delivered
        revenue = contract_mwh * customer_rate
        fuel_and_supply = average / o["load_gw"] * o["backup_gw"] * term["annual_hours"] * 1000 * backup_rate
        opex = case["field_opex"] * (
            o["first_year_opex"] + average / o["load_gw"] * o["pv_gw_dc"] * 1e6 * expenses["pv_opex_per_kw_year"]
            + cumulative_storage * expenses["storage_opex_fraction_of_storage_capital"]
        )
        capex = (1 - prep) * build_cost[i] + (prep * build_cost[i + 1] if i + 1 < len(years) else 0)
        total_capex += capex
        new_working_capital = revenue * expenses["working_capital_fraction_of_revenue"]
        net = revenue - fuel_and_supply - opex - capex - (new_working_capital - working_capital)
        working_capital = new_working_capital
        cash += net
        npv += net / (1 + discount) ** (i + 1)
        peak = max(peak, -cash)
        yield {
            "offer": label, "case": variant, "calendar_year": year, "q4_entry_load_gw": round(q4_capacity, 3),
            "ending_contract_design_gw": round(total_built, 3), "metered_scenario_twh": round(contract_mwh / 1e6, 3),
            "revenue": round(revenue), "firm_supply_cost": round(fuel_and_supply), "cash_opex": round(opex),
            "new_capex": round(capex), "cumulative_capex_incl_setup": round(total_capex), "cash_flow": round(net),
            "npv_including_setup": round(npv), "peak_cash_deficit": round(peak),
        }


def summarize(cfg, tests, groups):
    lines = [
        "# E-100 weather adequacy and ten-year firm-power projections", "",
        "| Dispatch case | Minimum ideal usable storage, TWh | Unserved hours / energy, TWh | Worst final 90 days, hours missed |",
        "|---|---:|---:|---:|",
    ]
    for label, row in tests.items():
        minimum = row["minimum_ideal_cyclic_storage_twh"]
        lines.append(f"| {label} | {minimum if minimum != '' else 'Energy or power deficit'} | "
                     f"{row['unserved_hours']:,} / {row['unserved_energy_twh']:.3f} | {row['worst_final_90_day_unserved_hours']:,} |")
    lines.extend([
        "",
        "| Offer | Case | Q4 2036 design GW | Y10 TWh | Y10 revenue / operating and supply cost, $bn | Capex / peak funding / NPV, $bn |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for (offer, case), rows in groups.items():
        target = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        last = rows[-1]
        lines.append(f"| {offer} | {case} | {target['q4_entry_load_gw']:.3f} | {last['metered_scenario_twh']:.1f} | "
                     f"{last['revenue'] / 1e9:.2f} / {(last['cash_opex'] + last['firm_supply_cost']) / 1e9:.2f} | "
                     f"{last['cumulative_capex_incl_setup']/1e9:.2f} / {last['peak_cash_deficit']/1e9:.2f} / {last['npv_including_setup']/1e9:.2f} |")
    lines.extend(["", "The illustrated contracted plant floor excludes new capex beyond the assumed replacement allowance and financing during build."])
    rate = cfg["term"]["discount_rate"]
    life = cfg["term"]["asset_years"]
    crf = rate / (1 - (1 + rate) ** -life)
    for offer in cfg["markets"]:
        last = groups[offer, "depicted_high"][-1]
        costs = crf * last["cumulative_capex_incl_setup"] + last["cash_opex"] + last["firm_supply_cost"]
        lines.append(f"- {offer} flat {life}-year high design floor is around ${costs / (last['metered_scenario_twh'] * 1e6):.0f}/MWh.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Frozen report snapshot root.")
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    native = load_dispatch(args.source or DEFAULT_REPORT / cfg["frozen_source"]["checkpoint"], cfg["frozen_source"])
    markets = cfg["markets"]
    literal = markets["compact_solar"]
    outage_start, outage_end = "20210215:0630", "20210219:0630"
    scenarios = {
        **markets,
        "compact_tolerant_at_ordinary_yield": {**literal, "load_gw": 49.5, "yield_multiplier": 1.0, "battery_gwh": 42520},
        "compact_literal_at_ordinary_yield": {**literal, "yield_multiplier": 1.0},
        "compact_lower_efficiency": {**literal, "rte": 0.82},
        "local_winter_firm_outage": {**markets["local_mixed"], "firm_outage": [outage_start, outage_end, 25]},
        "distributed_aggregate_winter_stress": {**markets["distributed"], "firm_outage": [outage_start, outage_end, 10]},
    }
    dispatch = {label: dispatch_case(native, cfg, label, spec) for label, spec in scenarios.items()}
    regions = cfg["distributed_region_loads_gw"]
    if len(regions) < 2 or not isclose(sum(map(sum, regions)), 55) or sum(map(len, regions)) < 4:
        raise ValueError("The depicted distributed layout misses the scale and geography gates.")
    if any(load < 0.5 for region in regions for load in region) or any(sum(region) < 5.5 for region in regions):
        raise ValueError("The depicted distributed layout misses minimum site or region loads.")
    if any(dispatch[label]["unserved_hours"] for label in markets):
        raise ValueError("A nominal high design misses a reference-weather interval.")
    if not isclose(sum(cfg["ramp"]), 1):
        raise ValueError("Deployment tranches do not sum to a full program.")
    groups = {
        (label, variant): list(finance(cfg, label, variant, spec, case, dispatch[
            "compact_literal_at_ordinary_yield" if variant == "downside" and label == "compact_solar"
            else "local_winter_firm_outage" if variant == "downside" and label == "local_mixed"
            else "distributed_aggregate_winter_stress" if variant == "downside" else label
        ]["served_fraction"]))
        for label, spec in markets.items()
        for variant, case in cfg["case_modifiers"].items()
    }
    write_rows(args.output / "dispatch.csv", list(dispatch.values()))
    write_rows(args.output / "annual.csv", [r for rows in groups.values() for r in rows])
    (args.output / "summary.md").write_text(summarize(cfg, dispatch, groups))


if __name__ == "__main__":
    main()
