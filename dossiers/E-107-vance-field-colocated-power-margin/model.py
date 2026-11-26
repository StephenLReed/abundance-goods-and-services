#!/usr/bin/env python3
"""Replay matched local and export economics using traced quarter-hour dispatch."""
import argparse
import csv
import gzip
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, U, INPUT = (A[key] for key in ("term", "source_gates", "commercial", "profiles"))
CASES = {name: A["cases"].get(case.get("inherit"), {}) | case for name, case in A["cases"].items()}
SITE_TZ = ZoneInfo("America/Chicago")
CAP = T["quarter_hours"]
SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance")


def annuity(rate, years):
    return rate / (1 - (1 + rate) ** (-years))


def load_traces(source):
    prices_path = source / "sources/vance-field-colocated-value/VM01-ERCOT-West-and-Houston-intervals-2021-25.csv.gz"
    weather_path = source / "sources/vance-field-firm-power/VP01-PVGIS-central-2015-23.json"
    price_years = {pair[0] for pair in INPUT["verification_pairs"]}
    weather = json.loads(weather_path.read_text())["outputs"]["hourly"]
    shapes = {
        row["time"][:11]: min(row["P"] / 1000, 1 / INPUT["dc_to_ac_ratio"]) * INPUT["pv_decrating"]
        for row in weather
    }
    settlements = defaultdict(list)
    with gzip.open(prices_path, "rt", newline="") as source_csv:
        for row in csv.DictReader(source_csv):
            utc = datetime.fromisoformat(row["utc_interval_start"])
            local = utc.astimezone(SITE_TZ)
            if local.year in price_years:
                settlements[local.year].append((utc, local.month, float(row["HB_WEST"])))
    traces = {}
    for price_year, weather_year in INPUT["verification_pairs"]:
        trace = []
        for utc, month, price in settlements[price_year]:
            if price_year == weather_year:
                key = utc.strftime("%Y%m%d:%H")
            else:
                key = f"{weather_year}{utc:%m%d:%H}"
            if key in shapes:
                trace.append((month, shapes[key] * CAP, price))
        assert len(trace) in (35040, 35016)
        traces[price_year, weather_year] = trace
    inputs = [(path.relative_to(source).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()) for path in (prices_path, weather_path)]
    return traces, inputs


def rollout(case_name):
    case = CASES[case_name]
    original = A["high_build" if case_name.startswith("depicted") else "central_build"]
    result = []
    previous_pv = previous_compute = live_pv = live_compute = 0
    delay_end = A["delay"]["first_year"] + A["delay"]["years"]
    for index in range(T["years"]):
        year = T["first_year"] + index
        pv = original["pv"][index] * case["scale_pv"]
        compute = original["compute"][index] * case["scale_compute"]
        factor = 1
        if case.get("delay") and A["delay"]["first_year"] <= year < delay_end:
            factor = A["delay"]["capacity_share"]
        live_pv += (pv - previous_pv) * factor
        live_compute += (compute - previous_compute) * factor
        result.append((year, live_pv, live_compute))
        previous_pv, previous_compute = pv, compute
    return result


def dispatch(trace, initial_pv, initial_compute, final_pv, final_compute, offer, case, *, upgrade_month=13, export_policy="merchant"):
    available = local_solar = imports = exports = unused = curtailed = loss = 0
    grid_revenue = 0
    soc = 0
    big_year_intervals = 0
    export_storage = export_policy in ("storage_merchant", "storage_ppa")
    contracted = export_policy in ("contracted", "storage_ppa")
    link_ratio = 0.80 if export_policy == "upgraded" else offer["export_link_per_pv_gw"]
    storage_ratio = U["export_storage_gwh_per_pv_gw"] if export_storage else offer["storage_gwh_per_gw_pv"]
    for local_month, per_gw, merchant_price in trace:
        pv, compute = (final_pv, final_compute) if local_month >= upgrade_month else (initial_pv, initial_compute)
        if pv >= G["nested_pv_gw"] - 1e-8:
            big_year_intervals += 1
        price = U["ppa_price"] if contracted else merchant_price
        export_limit = link_ratio * pv * CAP
        pv_gwh = pv * per_gw
        load = compute * case["draw"] * CAP
        capacity = storage_ratio * pv
        inverter = capacity / offer["minimum_hours_battery_inverter"] * CAP
        direct = min(load, pv_gwh)
        priority_sale = min(pv_gwh, export_limit) if export_storage and price > 0 else 0
        charge = min(pv_gwh - direct - priority_sale, inverter, max(0, capacity - soc) / U["battery_rte"])
        soc += charge * U["battery_rte"]
        discharge = min(load - direct, soc, inverter)
        soc -= discharge
        imported = load - direct - discharge if offer["backup"] else 0
        left = pv_gwh - direct - charge
        sold = priority_sale if export_storage else min(max(0, left), export_limit) if price > 0 else 0
        export_discharge = 0
        if export_storage and charge == 0 and (contracted or price >= U["merchant_battery_threshold"]):
            export_discharge = min(soc, inverter, export_limit - sold)
            soc -= export_discharge
        available += pv_gwh
        local_solar += direct + discharge
        imports += imported
        exports += sold + export_discharge
        curtailed += left - sold
        loss += charge * (1 - U["battery_rte"])
        grid_revenue += (sold + export_discharge) * 1000 * price
        unused += load - direct - discharge - imported
    assert abs(available - local_solar - exports - curtailed - loss - soc) <= max(1e-7, available * 1e-10)
    return {
        "available_mwh": available * 1000, "local_solar_mwh": local_solar * 1000, "import_mwh": imports * 1000,
        "export_mwh": exports * 1000, "curtailed_mwh": curtailed * 1000, "battery_loss_mwh": loss * 1000,
        "ending_solar_soc_mwh": soc * 1000, "unserved_flexible_load_mwh": unused * 1000, "export_revenue": grid_revenue,
        "nested_year_fraction": big_year_intervals / len(trace), "intervals": len(trace)
    }


def model_year(trace, name, case_name, year, pv, compute, final_pv=None, final_compute=None):
    offer, case = A["offers"][name], CASES[case_name]
    initial_pv, initial_compute = pv, compute * offer["compute_fraction"]
    ending_pv = pv if final_pv is None else final_pv
    ending_compute = initial_compute if final_compute is None else final_compute * offer["compute_fraction"]
    quarter = A["high_build"]["target_year_upgrade_quarter"]
    upgrade_month = 3 * (quarter - 1) + 1 if final_pv is not None else 13
    result = dispatch(trace, pv, initial_compute, ending_pv, ending_compute, offer, case, upgrade_month=upgrade_month)
    capex_factor = case["capex_multiplier"]
    average_pv = pv + (ending_pv - pv) * (13 - upgrade_month) / 12
    average_compute = initial_compute + (ending_compute - initial_compute) * (13 - upgrade_month) / 12
    average_battery = average_pv * offer["storage_gwh_per_gw_pv"]
    equipment_unit = 1e6 / U["energy_kwh_per_hour"] * U["hardware_per_equivalent_hour_unit"]
    equipment = average_compute * equipment_unit * capex_factor
    shell = average_compute * U["shell_per_gw"] * capex_factor
    storage = average_battery * U["battery_per_usable_gwh"] * capex_factor
    hardware_recovery = equipment * annuity(U["hardware_amortization_rate"], U["hardware_years"])
    shell_recovery = shell * annuity(T["discount_real"], U["shell_years"])
    battery_recovery = storage * annuity(T["discount_real"], U["battery_years"])
    hardware_opex = equipment * U["hardware_opex_share"]
    battery_opex = storage * U["battery_fixed_cost_share"]
    paid_hours = (result["local_solar_mwh"] + result["import_mwh"]) * 1000 / U["energy_kwh_per_hour"] * case["billable"]
    customer_cash = paid_hours * case["billed_price"]
    backup_recurrent = (
        result["import_mwh"] * U["local_backup_per_import_mwh"] * case["backup_multiplier"]
        + average_compute * U["local_reservation_per_gw"] * offer["backup"]
    )
    other_incremental_opex = paid_hours * U["local_network_per_billed_hour"] + hardware_opex + battery_opex
    contribution = (
        customer_cash + result["export_revenue"] - backup_recurrent - other_incremental_opex
        - hardware_recovery - shell_recovery - battery_recovery
    )
    available_mwh = result["available_mwh"]
    comparator = export_comparator(trace, initial_pv, ending_pv, average_pv, upgrade_month, case)
    diff = contribution - comparator[1]
    remote_reservation = average_compute * U["local_reservation_per_gw"]
    remote_work = (
        customer_cash - hardware_opex - hardware_recovery - shell_recovery
        - paid_hours * U["local_network_per_billed_hour"] - remote_reservation
        - (result["local_solar_mwh"] + result["import_mwh"]) * U["remote_service_test_import_mwh"]
    )
    share = result["local_solar_mwh"] / available_mwh if available_mwh else 0
    premium = diff / available_mwh if available_mwh else 0
    eligibility = pv >= G["minimum_pv_gw"] and initial_compute >= G["minimum_compute_gw"]
    modeled_pass = eligibility and share >= G["minimum_solar_capture"] and premium >= G["increment_per_available_mwh"]
    threshold_price = (
        case["billed_price"] + (G["increment_per_available_mwh"] * available_mwh - diff) / paid_hours
        if paid_hours else None
    )
    asset_pv = ending_pv * U["pv_per_dc_gw"] * capex_factor
    pv_opex = average_pv * U["pv_opex_per_dc_gw"]
    return {
        "year": year, "opening_pv_gw_dc": round(pv, 4), "closing_pv_gw_dc": round(ending_pv, 4),
        "opening_local_compute_gw": round(initial_compute, 4), "closing_local_compute_gw": round(ending_compute, 4),
        "year_end_usable_gwh": round(ending_pv * offer["storage_gwh_per_gw_pv"], 4), **result,
        "onsite_solar_fraction": round(share, 6), "paid_equivalent_hours": round(paid_hours),
        "compute_revenue": round(customer_cash), "total_revenue": round(customer_cash + result["export_revenue"]),
        "best_export_policy": comparator[0], "counterfactual_export_contribution": round(comparator[1]),
        "annual_local_contribution_before_common_pv": round(contribution),
        "increment_per_available_pv_mwh": round(premium, 2),
        "matched_remote_diff_per_pv_mwh": round((diff - remote_work) / available_mwh, 2) if available_mwh else 0,
        "min_net_price_per_billed_hour": round(threshold_price, 4) if threshold_price is not None else None,
        "scoreable_physical_eligible": int(eligibility), "modeled_source_pass": int(modeled_pass),
        "modeled_nested_pass": int(modeled_pass and result["nested_year_fraction"] >= G["nested_year_fraction"]),
        "cash_opex": round(backup_recurrent + other_incremental_opex + pv_opex),
        "project_margin_after_common_pv_per_mwh": round((contribution - pv_opex - asset_pv * annuity(T["discount_real"], U["pv_years"])) / available_mwh, 2) if available_mwh else 0,
        "asset_excluding_refresh": round(
            asset_pv + ending_compute * (equipment_unit + U["shell_per_gw"]) * capex_factor
            + ending_pv * offer["storage_gwh_per_gw_pv"] * U["battery_per_usable_gwh"] * capex_factor
        ),
        "closing_equipment_value_at_new_cost": round(ending_compute * equipment_unit * capex_factor)
    }


def export_comparator(trace, pv, end_pv, avg_pv, upgrade_month, case):
    scores = {}
    for policy in ("merchant", "contracted", "upgraded", "storage_merchant", "storage_ppa"):
        export = dispatch(trace, pv, 0, end_pv, 0, A["offers"]["export_only"], case, upgrade_month=upgrade_month, export_policy=policy)
        charge = 0
        if policy == "upgraded":
            charge = 0.40 * avg_pv * U["link_upgrade_per_incremental_gw"] * (
                annuity(T["discount_real"], U["link_years"]) + U["link_upgrade_fixed_cost_share"]
            )
        if policy in ("storage_merchant", "storage_ppa"):
            charge = U["export_storage_gwh_per_pv_gw"] * avg_pv * U["battery_per_usable_gwh"] * (
                annuity(T["discount_real"], U["battery_years"]) + U["battery_fixed_cost_share"]
            )
        scores[policy] = export["export_revenue"] - charge
    return max(scores.items(), key=lambda result: result[1])


def forecast(trace, name, case_name):
    capital = receivables = cumulative = peak = npv = previous_hardware = 0
    due = defaultdict(int)
    rows = []
    for year, pv, compute in rollout(case_name):
        late = case_name == "depicted_high" and year == T["target_year"]
        model = model_year(trace, name, case_name, year, pv, compute, final_pv=G["depicted_end_gw"] if late else None, final_compute=70 if late else None)
        incremental_capex = max(0, model["asset_excluding_refresh"] - capital)
        first_fill = max(0, model["closing_equipment_value_at_new_cost"] - previous_hardware)
        refresh = due.pop(year, 0)
        due[year + U["hardware_years"]] += refresh + first_fill
        new_receivables = model["total_revenue"] * T["working_capital"]
        cash = model["total_revenue"] - model["cash_opex"] - incremental_capex - refresh - (new_receivables - receivables)
        capital = model["asset_excluding_refresh"]
        previous_hardware = model["closing_equipment_value_at_new_cost"]
        receivables = new_receivables
        cumulative += cash
        npv += cash / (1 + T["discount_real"]) ** (year - T["first_year"] + 1)
        peak = max(peak, -cumulative)
        rows.append({
            "offer": name, "case": case_name, **model, "new_capex": incremental_capex, "refresh_cash_capex": refresh,
            "annual_cash": round(cash), "ten_year_cash_to_date": round(cumulative),
            "npv_to_date": round(npv), "peak_financing_gap": round(peak)
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    traces, inputs = load_traces(parser.parse_args().source)
    trace = traces[INPUT["cash_price_year"], INPUT["cash_weather_year"]]
    annual = [row for name in A["offers"] for case in CASES for row in forecast(trace, name, case)]
    verification = []
    for (price_year, weather_year), historical in traces.items():
        for name in A["offers"]:
            verification.append({
                "offer": name, "price_year": price_year, "weather_year": weather_year,
                **model_year(historical, name, "central", 2036, 5.6, 1.1)
            })
    lines = [
        "# E-107 replay", "", "Cash in real 2026 USD. The main cash case uses a paired seasonal PV trace and observed 2025 settlement timing. Qualifying forecast screens require independent contract and field evidence.", "",
        "| Offer | Case | 2036 PV reaching compute | Premium over best feasible export $/MWh | Matched remote difference $/MWh | 2036 revenue $bn | 10-year NPV $bn | Peak cash gap $bn |",
        "|---|---|---:|---:|---:|---:|---:|---:|"
    ]
    for index in range(0, len(annual), T["years"]):
        tranche = annual[index:index + T["years"]]
        first, last = tranche[-2:]
        lines.append(
            f"| {first['offer']} | {first['case']} | {first['onsite_solar_fraction']:.1%} | "
            f"{first['increment_per_available_pv_mwh']:.2f} | {first['matched_remote_diff_per_pv_mwh']:.2f} | "
            f"{first['total_revenue']/1e9:,.2f} | {last['npv_to_date']/1e9:,.2f} | {last['peak_financing_gap']/1e9:,.2f} |"
        )
    high = next(row for row in annual if row["year"] == 2036 and row["offer"] == "firm_colocated" and row["case"] == "depicted_high")
    assert high["closing_pv_gw_dc"] == G["depicted_end_gw"] and high["modeled_nested_pass"] == 1
    assert all(row["onsite_solar_fraction"] == 0 for row in annual if row["offer"] == "export_only")
    assert all(row["intervals"] == 35040 for row in annual)
    assert all(row["refresh_cash_capex"] >= 0 for row in annual)
    control = next(row for row in verification if row["offer"] == "firm_colocated" and row["price_year"] == 2025)
    market = A["market"]
    twh_per_dc_gw = control["available_mwh"] / 1e6 / market["initial_serviceable_pv_dc_gw"]
    equivalent_dc_gw = market["ercot_2025_solar_capacity_rating_gw"] * INPUT["dc_to_ac_ratio"]
    screen = market["illustrative_price_per_available_mwh"]
    lines.extend([
        "", f"Regional PV management TAM proxy at the 2025 ERCOT rating and illustrative DC uplift: {equivalent_dc_gw:.2f} GW-DC "
        f"equivalent and ${equivalent_dc_gw * twh_per_dc_gw * screen / 1000:.2f}bn/year modeled energy value.",
        "", f"Initial serviceable project: {market['initial_serviceable_pv_dc_gw']:g} GW-DC and "
        f"${market['initial_serviceable_pv_dc_gw'] * twh_per_dc_gw * screen:.0f}m/year modeled PV energy value."
    ])
    lines.extend(["", "Input SHA-256 digests", ""])
    lines.extend(f"- `{digest}` for `{path}`" for path, digest in inputs)
    lines.append("")
    write_rows(HERE / "projections/annual.csv", annual)
    write_rows(HERE / "projections/trace_checks.csv", verification)
    (HERE / "projections/summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
