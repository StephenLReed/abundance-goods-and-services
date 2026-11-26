#!/usr/bin/env python3
"""Replay infrastructure tranches and cash without importing parent-project cash twice."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, U, OIL = (A[name] for name in ("term", "gates", "unit_economics", "oil"))
CASES = {
    name: A["cases"].get(v.get("inherit"), {}) | v for name, v in A["cases"].items()
}
HOURS = T["days_per_year"] * 24


def month(date):
    year, number = (int(part) for part in date.split("-"))
    return year * 12 + number - 1


def fraction(when, start, finish):
    return max(0, min(1, (when - start + 1) / (finish - start + 1)))


def schedule(offer, case):
    phases = []
    for index, commitment in enumerate(offer["segments"]):
        start = max(month(commitment), month(case["land_signed_assumption"]) + 1 + index)
        delay = case["delay"] if index > 0 else 0
        finishes = [month(offer[f"{asset}_done"][index]) + delay for asset in ("pv", "battery", "campus")]
        phases.append((start, *finishes))
    return phases


def physical_state(when, phases, case):
    pv = battery = shell = shell_capex = pv_capex = battery_capex = 0
    sites = 0
    for index, (start, pv_finish, battery_finish, shell_finish) in enumerate(phases):
        pv_capex += case["pv"][index] * fraction(when, start, pv_finish)
        battery_capex += case["battery"][index] * fraction(when, start, battery_finish)
        shell_capex += case["sites"][index] * case["site_gw"] * fraction(when, start, shell_finish)
        pv += case["pv"][index] * fraction(when, start + 10, pv_finish)
        battery += case["battery"][index] * fraction(when, start + 10, battery_finish)
        count = int(case["sites"][index] * fraction(when, start + 10, shell_finish) + 1e-9)
        sites += count
        shell += count * case["site_gw"]
    return (pv, battery, shell, sites), (pv_capex, battery_capex, shell_capex)


def oil_debt(mw, price, delivery):
    gross = mw * HOURS * delivery * price
    annuity = (1 - (1 + OIL["loan_rate"])**(-OIL["term"])) / OIL["loan_rate"]
    return gross * OIL["cash_available_share"] / OIL["debt_coverage"] * annuity


def simulate(name, case_name):
    offer, case = A["offers"][name], CASES[case_name]
    phases = schedule(offer, case)
    first = month(T["start"])
    oil_begin = month(offer["oil_commit"]) + 8
    fixed = offer["setup_m"] * 1e6
    npv = cumulative = -fixed
    peak = fixed
    old_capex = 0
    old_sites = 0
    rows = []
    for year_index in range(T["years"]):
        year = first // 12 + year_index
        pv_mwh = onsite = imports = exports = oil_mwh = oil_cost = 0
        rent = access = power_bill = power_cost = op_cost = tier_hardware = 0
        capital = old_capex
        for when in range(year * 12, year * 12 + 12):
            (pv, battery, shell, sites), spent = physical_state(when, phases, case)
            pv_capex, batt_capex, campus_capex = spent
            capital = case["cost"] * 1e9 * (
                pv_capex * U["pv_bn_per_gw"] + batt_capex * U["battery_bn_per_usable_gwh"]
                + campus_capex * U["shell_bn_per_gw"] * offer["shell_factor"]
            )
            oil_load = HOURS / 12 * case["oil_mw"] * OIL["delivery_fraction"] if oil_begin <= when < oil_begin + 12 * OIL["term"] else 0
            generation = pv * 1000 * HOURS / 12 * U["net_pv_cf_dc"]
            oil_solar = min(oil_load, generation)
            oil_cost += (oil_load - oil_solar) * U["oil_purchased_shaped_per_mwh"]
            pv_after_oil = generation - oil_solar
            local_load = shell * 1000 * HOURS / 12 * case["draw"]
            local_match = U["pv_energy_concurrent_fraction"] * offer["internal_energy_match_factor"]
            direct = min(local_load, pv_after_oil * local_match)
            storage_charge = min(
                pv_after_oil - direct, battery * 1000 * U["storage_cycles_per_year"] / 12,
                (local_load - direct) / U["storage_round_trip"]
            )
            supply = direct + storage_charge * U["storage_round_trip"]
            purchase = local_load - supply
            export = pv_after_oil - direct - storage_charge
            assert min(generation, purchase, export) >= -1e-7
            assert abs(generation - (oil_solar + supply + export + storage_charge * (1 - U["storage_round_trip"]))) < 1e-5
            onsite += supply
            oil_mwh += oil_load
            pv_mwh += generation
            imports += purchase
            exports += export
            rent += shell * 1e6 * case["paid_share"] * case["price"] * U["shell_rent_per_committed_kw_month"]
            access += shell * 1e6 * (1 + U["firm_contingency_fraction"]) * U["peak_reservation_per_kw_month"]
            power_bill += local_load * U["power_pass_through_per_mwh"]
            power_cost += purchase * U["net_external_firm_per_mwh"] * offer["firm_cost_factor"]
            op_cost += (pv * U["pv_opex_m_per_gw"] + battery * U["storage_opex_m_per_gwh"] + shell * U["shell_opex_m_per_gw"]) * 1e6 / 12
            tier_hardware += (sites - old_sites) * case["site_gw"] * U["tenant_hardware_bn_per_gw"] * 1e9 * case["cost"]
            old_sites = sites
        capex = capital - old_capex
        old_capex = capital
        revenue = rent + power_bill + exports * U["pv_export_price_per_mwh"] + oil_mwh * OIL["price_per_mwh"]
        cash = revenue - op_cost - power_cost - access - oil_cost - capex
        cumulative += cash
        npv += cash / (1 + T["real_discount"]) ** (year_index + 1)
        peak = max(peak, -cumulative)
        rows.append({
            "offer": name, "case": case_name, "year": year, "year_end_pv_gw": round(pv, 4),
            "year_end_usable_gwh": round(battery, 4), "year_end_discharge_gw": round(battery / 4, 4),
            "year_end_facility_gw": round(shell, 4), "year_end_campuses": sites,
            "pv_mwh": round(pv_mwh), "onsite_compute_mwh": round(onsite), "external_compute_mwh": round(imports),
            "exported_pv_mwh": round(exports), "oil_delivered_mwh": round(oil_mwh),
            "powered_shell_revenue": round(rent), "metered_electricity_charges": round(power_bill),
            "external_compute_energy_cost": round(power_cost), "firm_capacity_reservation": round(access),
            "oil_import_energy_cost": round(oil_cost), "total_revenue": round(revenue),
            "asset_operating_cost": round(op_cost), "new_capex": round(capex), "emplaced_asset_capex": round(capital + fixed),
            "indicative_tenant_first_fill_capex_excluded": round(tier_hardware), "cash_flow": round(cash),
            "cash_full_period_including_setup": round(cumulative), "discounted_cash_through_year": round(npv),
            "peak_funding_gap": round(peak)
        })
    return phases, rows


def score(name, case, phases, rows):
    plan, offer = CASES[case], A["offers"][name]
    q4 = month(T["score_quarter"])
    # Use capacities already online before the measured window starts.
    (pv, battery, shell, sites), _ = physical_state(q4 - 1, phases, plan)
    draw = shell * plan["draw"]
    linked = all(
        span <= G["maximum_gap_months"] and min(shares) + 1e-10 >= G["minimum_phase_fraction"]
        for span, shares in [
            (max(phase[1:]) - min(phase[1:]), (plan["pv"][i] / sum(plan["pv"]), plan["battery"][i] / sum(plan["battery"]), plan["sites"][i] / sum(plan["sites"])))
            for i, phase in enumerate(phases)
        ]
    )
    linked = linked and all(max(phase[1:]) < q4 for phase in phases)
    land = OIL["land_acres"] >= G["minimum_land_acres"]
    oil_first = (
        month(offer["oil_commit"]) < phases[0][0] and plan["oil_mw"] >= G["minimum_oil_mw"]
        and OIL["term"] >= G["minimum_oil_term"]
    )
    geography = offer["compact_square_miles"]
    compact = geography is not None and geography <= G["maximum_footprint_square_miles"]
    upper = (
        pv + 1e-10 >= G["minimum_pv_gw"] and battery >= G["minimum_usable_gwh"]
        and battery / 4 >= G["minimum_battery_gw"] and shell >= G["minimum_facility_gw"]
        and sites >= G["minimum_sites"] and draw >= G["minimum_average_draw_gw"]
    )
    small = (
        pv >= G["small_pv_gw"] and battery >= G["small_usable_gwh"] and shell >= G["small_facility_gw"]
        and battery / 4 >= G["small_battery_gw"] and draw >= 0.75 * G["small_facility_gw"]
    )
    land_year = month(plan["land_signed_assumption"]) // 12
    exact_prefix = land and land_year == G["strict_land_year"] and oil_first
    relaxed_prefix = land and land_year <= G["relaxed_land_year"] and oil_first
    distributed = (
        (upper or (pv * HOURS * U["net_pv_cf_dc"] / 1000 >= G["alternative_supply_twh"]
                   and battery >= G["minimum_usable_gwh"] and battery / 4 >= G["minimum_battery_gw"]
                   and shell >= G["minimum_facility_gw"] and draw >= G["minimum_average_draw_gw"]
                   and sites >= G["minimum_sites"]))
        and offer["projects"] >= G["alternative_projects"] and offer["regions"] >= G["alternative_balancing_regions"]
    )
    depicted = (
        compact and upper and pv >= G["depicted_pv_gw"] and shell >= G["depicted_facility_gw"]
        and sites >= G["depicted_facility_gw"] and geography <= G["depicted_square_miles"]
    )
    profiles = [physical_state(when, phases, plan)[0] for when in range(month(T["start"]), q4)]
    windows = [(before, after) for before, after in zip(profiles, profiles[12:])]
    rates = [max(after[index] - before[index] for before, after in windows) for index in (0, 1, 3)]
    physical_first_tranche = (
        plan["pv"][0] * U["pv_bn_per_gw"] + plan["battery"][0] * U["battery_bn_per_usable_gwh"]
        + plan["sites"][0] * plan["site_gw"] * U["shell_bn_per_gw"] * offer["shell_factor"]
    ) * plan["cost"] * 1e9
    return {
        "offer": name, "case": case, "q4_entry_solar_gw_dc": round(pv, 3), "q4_usable_storage_gwh": round(battery, 3),
        "q4_discharge_gw": round(battery / 4, 3), "q4_campuses": sites, "q4_facility_gw": round(shell, 3),
        "average_draw_design_gw": round(draw, 3), "q4_design_twh": round(draw * T["operating_hours"] / 1000, 3),
        "strict_land_and_oil_first_assumed": int(exact_prefix), "three_linked_tranches": int(linked),
        "tolerant_compact_plan": int(compact and linked and upper and exact_prefix),
        "exact_compact_plan": int(depicted and linked and exact_prefix),
        "small_relaxed_timing_plan": int(compact and linked and small and relaxed_prefix),
        "distributed_equivalent_plan": int(distributed), "required_firm_access_with_reserve_gw": round(shell * (1 + U["firm_contingency_fraction"]), 3),
        "oil_debt_screen": round(oil_debt(plan["oil_mw"], OIL["price_per_mwh"], OIL["delivery_fraction"])),
        "first_tranche_asset_capex": round(physical_first_tranche),
        "assumed_oil_advance": OIL["assumed_advance"],
        "first_tranche_oil_debt_fraction": round(oil_debt(plan["oil_mw"], OIL["price_per_mwh"], OIL["delivery_fraction"]) / physical_first_tranche, 6),
        "required_battery_nameplate_gwh": round(battery / U["usable_battery_fraction"], 3),
        "peak_rolling_12m_solar_gw_dc": round(rates[0], 3), "peak_rolling_12m_usable_storage_gwh": round(rates[1], 3),
        "peak_rolling_12m_campuses": int(rates[2]),
        "npv_ten_years": rows[-1]["discounted_cash_through_year"],
        "peak_sponsor_gap": rows[-1]["peak_funding_gap"]
    }


def date_label(when):
    return f"{when // 12:04d}-{when % 12 + 1:02d}"


def phase_ledger(offer_name, case_name, phases):
    case = CASES[case_name]
    for index, (start, pv_end, battery_end, site_end) in enumerate(phases):
        pv_gw = case["pv"][index]
        annual_rate = pv_gw * 12 / (pv_end - start - 10 + 1)
        onsite_fte = annual_rate * 1e9 / U["panel_w"] * U["field_minutes_per_panel"] / (60 * U["field_hours_per_fte"])
        yield {
            "offer": offer_name, "case": case_name, "tranche": index + 1, "commitment": date_label(start),
            "pv_gw_dc": pv_gw, "pv_complete": date_label(pv_end), "usable_gwh": case["battery"][index],
            "battery_complete": date_label(battery_end), "campus_count": case["sites"][index],
            "facility_gw": round(case["sites"][index] * case["site_gw"], 3), "campus_complete": date_label(site_end),
            "milestone_span_months": max(pv_end, battery_end, site_end) - min(pv_end, battery_end, site_end),
            "pv_annualized_delivery_gw": round(annual_rate, 3), "manual_pv_module_field_fte": round(onsite_fte)
        }


def main():
    annual = []
    screens = []
    phases_all = []
    lines = [
        "# E-106 replay", "", "Figures in real 2026 USD. All chronology and delivery screens are conditional. A modeled date carries no claim of a signed instrument or completed project.", "",
        "| Offer | Case | Q4 PV / facility GW | Q4 usable GWh | Q4 mean draw GW | Exact / smaller relaxed / distributed plan | 2036 revenue $bn | 10-year NPV $bn | Peak cash gap $bn |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|"
    ]
    for name in A["offers"]:
        for case in CASES:
            phases, rows = simulate(name, case)
            result = score(name, case, phases, rows)
            annual.extend(rows)
            screens.append(result)
            phases_all.extend(phase_ledger(name, case, phases))
            last = rows[-1]
            lines.append(
                f"| {name} | {case} | {result['q4_entry_solar_gw_dc']:g} / {result['q4_facility_gw']:g} | "
                f"{result['q4_usable_storage_gwh']:g} | {result['average_draw_design_gw']:g} | "
                f"{result['exact_compact_plan']} / {result['small_relaxed_timing_plan']} / {result['distributed_equivalent_plan']} | "
                f"{last['total_revenue']/1e9:,.2f} | {last['discounted_cash_through_year']/1e9:,.2f} | {last['peak_funding_gap']/1e9:,.2f} |"
            )
    compact = next(r for r in screens if r["offer"] == "oilfield_first" and r["case"] == "depicted_high")
    assert compact["exact_compact_plan"] == 1
    assert all(not r["exact_compact_plan"] for r in screens if r is not compact)
    assert all(r["peak_sponsor_gap"] >= 0 for r in screens)
    assert next(r for r in screens if r["offer"] == "oilfield_first" and r["case"] == "central")["small_relaxed_timing_plan"] == 1
    assert next(r for r in screens if r["offer"] == "distributed" and r["case"] == "depicted_high")["distributed_equivalent_plan"] == 1
    market = A["market"]
    shell_price = U["shell_rent_per_committed_kw_month"] * 12 * 1e6
    market_gw = market["compute_reference_us_2030_twh"] * 1000 / (HOURS * market["contract_draw_fraction"])
    oil_gw = market["permian_peak_2030_gw"]
    oil_screen = oil_gw * 1000 * HOURS * OIL["delivery_fraction"] * OIL["price_per_mwh"]
    lines.extend([
        "", f"Historical 2028 data-center scenarios of {market['compute_reference_us_2028_low_twh']}–{market['compute_reference_us_2028_high_twh']} TWh and a later 2030 reference of {market['compute_reference_us_2030_twh']} TWh are scale anchors. "
        f"The latter implies a gross national shell equivalent of {market_gw:.1f} GW or ${market_gw * shell_price / 1e9:.2f}bn/year at the planning rent. "
        f"Initial compute SAM is {market['compute_initial_sam_gw']} GW and ${market['compute_initial_sam_gw'] * shell_price / 1e9:.2f}bn/year.",
        "", f"Oilfield scale proxy is ${oil_screen / 1e9:.2f}bn/year gross at {oil_gw:g} GW of planning demand. "
        f"The narrowly serviceable contract screen is ${oil_screen * market['oil_sam_fraction'] / 1e6:.1f}m/year.",
        "", f"High compact build peaks at {compact['peak_rolling_12m_solar_gw_dc']:g} GW-DC, "
        f"{compact['peak_rolling_12m_usable_storage_gwh']:g} GWh and {compact['peak_rolling_12m_campuses']} campuses in their respective rolling years. "
        "The three peaks can occur in different periods.",
        "", f"At 30% delivery and $45/MWh, indicative debt service capacity is ${oil_debt(109, 45, 0.30)/1e6:.1f}m for 109 MW and ${oil_debt(1000, 45, 0.30)/1e6:.1f}m for 1 GW.",
        "", "Powered-shell sponsor cash includes power purchases, capacity access and a modeled oil delivery cost. Tenant hardware first fill is tracked separately. Capacity rights, hour-by-hour physical deliverability and independent meter history require separate acceptance.", ""
    ])
    write_rows(HERE / "projections" / "annual.csv", annual)
    write_rows(HERE / "projections" / "gates.csv", screens)
    write_rows(HERE / "projections" / "phases.csv", phases_all)
    (HERE / "projections" / "summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
