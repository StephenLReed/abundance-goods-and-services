#!/usr/bin/env python3
"""Replay paid carts, destination use, building installation and coverage finance."""
import json
import sys
from math import ceil, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, O = (A[k] for k in ("term", "source", "operations"))
CASES = {name: A["cases"].get(case.get("inherit"), {}) | case for name, case in A["cases"].items()}
POP = {name: round(entry["occupied_anchor"] * entry["suites_per_office_building"] * entry["occupancy"])
       for name, entry in A["population"].items()}


def buyer_and_evidence(offer, spec, case, domain):
    chance = prod(min(0.999, max(0, value + case["chain_add"])) for value in offer["chain"])
    blocks_earn = (1 - (1 - chance)**case["block_requests"])**G["blocks"]
    installed_and_proven_fraction = case["evidence_given_active"] * blocks_earn
    capital_in_place = spec["installation_billed"] * case["price"] + spec["buyer_finish_extra"] * case["cost"]
    recurring = capital_in_place * O["annualized_capital_share"] + spec["annual_service"] * case["price"]
    minutes = chance * O["minutes_saved_success"] - (1 - chance) * O["minutes_added_failure"]
    savings_per_request = minutes / 60 * O["paid_hour_value"]
    daily = A["population"][domain]["weekday_transfers_central"]
    return {
        "measured_site_quality_assumed": round(chance, 8),
        "three_block_use_given_paid_active": round(installed_and_proven_fraction, 8),
        "capital_in_place_buyer": round(capital_in_place), "annualized_customer_gross_charge": round(recurring),
        "payback_transfer_count_per_workday": round(recurring / (O["workdays"] * savings_per_request), 3) if savings_per_request > 0 else None,
        "annual_owner_value_after_charge_before_any_grant": round(savings_per_request * O["workdays"] * daily - recurring),
        "modeled_paid_active_needed_for_99": ceil(0.99 * POP[domain] / installed_and_proven_fraction) if installed_and_proven_fraction else None
    }


def rollout_domain(name, case_name, domain):
    offer, case = A["offers"][name], CASES[case_name]
    spec = offer[domain]
    market = POP[domain]
    high = case_name.startswith("depicted")
    curve = [market * fraction for fraction in A["national_high_install_curve"]] if high else spec["central_new"]
    qualified_year = O["planned_robot_install_year"] + case.get("delay", False) * O["delay_years"]
    total_installed = active = wc = installed_capacity = 0
    placements_by_year = []
    records = []
    screen = buyer_and_evidence(offer, spec, case, domain)
    for i, aimed in enumerate(curve):
        year = T["first_year"] + i
        delay = O["planned_robot_install_year"] <= year < qualified_year
        support = year >= qualified_year
        new = min(round(aimed * case["scale"] * (O["delayed_install_factor"] if delay else 1)), market - total_installed)
        total_installed += new
        capacity_capex = max(0, new - installed_capacity) * offer["new_installation_capacity_capex_per_unit_of_peak_year"] * case["cost"]
        installed_capacity = max(installed_capacity, new)
        life = O["cart_service_life_years"]
        expiring = placements_by_year[i - life] * case["retention"]**life if offer["automatic"] and i >= life else 0
        replacements = expiring * spec["equipment_and_warranty"] * O["replacement_cart_share_of_initial_hardware_cost"] * case["cost"]
        placements_by_year.append(new)
        prior = round(active * case["retention"])
        active = prior + new
        active_need = round(active * screen["three_block_use_given_paid_active"])
        physical_eligible = offer["dedicated"] and offer["automatic"] and offer["opening_m"] <= G["opening_max_m"]
        verified_hatch = active_need if physical_eligible and screen["measured_site_quality_assumed"] >= G["timely_threshold"] else 0
        bill_install = new * spec["installation_billed"] * case["price"]
        bill_service = (prior + 0.5 * new) * spec["annual_service"] * case["price"]
        public = bill_install * case["public_install_share"]
        gross = bill_install + bill_service
        hours = spec["installation_hours_robot_supported" if support else "installation_hours_staffed"]
        staffed_delivery_hours = (prior + 0.5 * new) * A["population"][domain]["weekday_transfers_central"] * O["workdays"] * spec.get("staffed_minutes_per_transfer", 0) / 60
        opex = (
            new * (spec["equipment_and_warranty"] + hours * O["site_hour_rate"])
            + (prior + 0.5 * new) * spec["annual_support"] + staffed_delivery_hours * O["paid_hour_value"]
        ) * case["cost"]
        now_wc = gross * T["working_capital_share"]
        cash = gross - opex - replacements - capacity_capex - (now_wc - wc)
        wc = now_wc
        new_scenario = min(new, O["housing_new_units_per_year_reference"] if high else round(new * 0.35)) if domain == "home" else 0
        records.append({
            "offer": name, "case": case_name, "domain": domain, "year": year, "anchor_destinations": market,
            "new_destination_installs": new, "new_construction_homes_proxy": new_scenario,
            "existing_converted_home_destinations": new - new_scenario if domain == "home" else 0,
            "unique_installations_total": total_installed, "active_paid_destinations": active,
            "simulated_verified_destinations_any_method": active_need, "qualifying_small_hatch_use_destinations": verified_hatch,
            "qualifying_small_hatch_use_share": round(verified_hatch / market, 8),
            "installed_cart_equivalents_needed": ceil(active / spec["destinations_per_cart"]) if offer["automatic"] else 0,
            "paid_installation_hours": round(new * hours), "human_delivery_hours_ordinary_service": round(staffed_delivery_hours),
            "provider_revenue_including_public_contracts": round(gross),
            "public_installation_share_of_revenue": round(public), "buyer_install_and_service_billing": round(gross - public),
            "cash_opex": round(opex), "cart_replacement_cash": round(replacements),
            "growth_capital": round(capacity_capex), "cash_before_overhead": round(cash),
            **screen
        })
        assert 0 <= verified_hatch <= active_need <= active <= total_installed <= market
    return records


def main():
    annual = []
    details = []
    lines = [
        "# E-146 replay", "", "Financial values in real 2026 USD. A conditional deployment replay cannot establish actual paid sites or national use.", "",
        "| Offer | Case | 2036 active destinations | Homes / offices qualifying small hatch | 2036 revenue $bn | 10-year NPV $bn | Peak cash gap $bn |",
        "|---|---|---:|---|---:|---:|---:|"
    ]
    for name, offer in A["offers"].items():
        for case in CASES:
            paths = [rollout_domain(name, case, domain) for domain in POP]
            for path in paths:
                details.extend(path)
            npv = cumulative = -offer["setup"]
            peak = -cumulative
            for i, (home, office) in enumerate(zip(*paths, strict=True), start=1):
                cash = home["cash_before_overhead"] + office["cash_before_overhead"] - offer["yearly_overhead"]
                cumulative += cash
                npv += cash / (1 + T["real_discount"])**i
                peak = max(peak, -cumulative)
                limiting = min(row["qualifying_small_hatch_use_share"] for row in (home, office))
                line = {
                    "offer": name, "case": case, "year": home["year"],
                    "active_paid_destinations": home["active_paid_destinations"] + office["active_paid_destinations"],
                    "new_destinations": home["new_destination_installs"] + office["new_destination_installs"],
                    "home_verified_share": home["qualifying_small_hatch_use_share"],
                    "office_verified_share": office["qualifying_small_hatch_use_share"],
                    "both_site_types_planning_candidates": int(offer["automatic"] and all(
                        row["modeled_paid_active_needed_for_99"] and row["active_paid_destinations"] >= 2
                        and row["measured_site_quality_assumed"] >= G["timely_threshold"] for row in (home, office))),
                    "2036_existing_housing_conversion_rate_per_field_day": round(home["existing_converted_home_destinations"] / O["deadline_field_days_for_2036"]) if home["year"]==G["target_year"] else 0,
                    "install_fte_equiv": round((home["paid_installation_hours"] + office["paid_installation_hours"]) / O["field_effective_hours_per_worker"]),
                    "paid_staff_delivery_hours": home["human_delivery_hours_ordinary_service"] + office["human_delivery_hours_ordinary_service"],
                    "provider_revenue": home["provider_revenue_including_public_contracts"] + office["provider_revenue_including_public_contracts"],
                    "public_funded_component": home["public_installation_share_of_revenue"] + office["public_installation_share_of_revenue"],
                    "provider_cash_opex": home["cash_opex"] + office["cash_opex"] + offer["yearly_overhead"],
                    "setup_capital": offer["setup"] if i == 1 else 0, "growth_capital": home["growth_capital"] + office["growth_capital"],
                    "cart_replacement_cash": home["cart_replacement_cash"] + office["cart_replacement_cash"],
                    "unlevered_cash": cash - (offer["setup"] if i == 1 else 0),
                    "cash_npv_to_date": round(npv), "peak_funding_gap": round(peak)
                }
                for t in G["reported_penetrations"]:
                    line[f"meets_joint_{round(t*100)}pct_arithmetic"] = int(limiting >= t)
                annual.append(line)
            lines.append(f"| {name} | {case} | {line['active_paid_destinations']:,} | {line['home_verified_share']:.2%} / {line['office_verified_share']:.2%} | "
                         f"{line['provider_revenue']/1e9:.3f} | {line['cash_npv_to_date']/1e9:.3f} | {line['peak_funding_gap']/1e9:.3f} |")
    high = next(row for row in annual if row["offer"] == "dedicated_hatch_and_locking_receiver" and row["case"] == "depicted_high" and row["year"] == 2036)
    assert high["meets_joint_99pct_arithmetic"]
    assert all(row["year"] <= G["target_year"] for row in annual)
    assert all(not row["home_verified_share"] for row in annual if row["offer"] != high["offer"])
    market = []
    for domain, jobs in POP.items():
        for name, offer in A["offers"].items():
            opening = offer[domain]["installation_billed"]
            accessible = A["population"][domain]["fit_and_paid_market_initial_share"]
            market.append({"offer": name, "domain": domain, "sizing_denominator": jobs, "gross_one_install_tam": jobs * opening,
                           "first_market_destinations": round(jobs * accessible), "initial_install_sam": round(jobs * accessible * opening),
                           "annual_service_sam_at_full_initial_reach": round(jobs * accessible * offer[domain]["annual_service"])})
    lines.extend([
        "", f"At fixed national sizing denominators, 99% requires at least {ceil(POP['home']*.99):,} qualifying occupied homes "
        f"and {ceil(POP['office']*.99):,} qualifying assumed office suites. Office suites are a modeled denominator.",
        "", f"Completing the high case's original 2036 existing-home conversions by the start of the audit quarter takes about "
        f"{high['2036_existing_housing_conversion_rate_per_field_day']:,} destinations per modeled field day.",
        "", "The high case presumes almost complete site rights, very low net annual loss of active destinations and monthly verified use. "
        "Existing providers' deliveries do not measure either prevalence denominator.", ""
    ])
    write_rows(HERE / "projections/annual.csv", annual)
    write_rows(HERE / "projections/destination_cohorts.csv", details)
    write_rows(HERE / "projections/markets.csv", market)
    (HERE / "projections/summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
