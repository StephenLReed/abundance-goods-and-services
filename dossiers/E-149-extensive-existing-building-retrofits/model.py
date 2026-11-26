#!/usr/bin/env python3
"""Replay deduplicated surviving-building cohorts, measured energy and funded delivery."""
import json
import sys
from math import ceil
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, P = (A[k] for k in ("term", "source", "program"))
CASES = {name: A["cases"].get(case.get("inherit"), {}) | case for name, case in A["cases"].items()}
SURVIVING = {key: round(value["base_stock"] * value["survival"]) for key, value in A["strata"].items()}
TOTAL_STOCK = sum(SURVIVING.values())


def cohort(offer, case_name, key):
    case = CASES[case_name]
    buyer = A["strata"][key]
    design = A["offers"][offer][key]
    high = case_name.startswith("depicted")
    curve = A["launch"]["high" if high else offer]
    robot_year = P["robot_ops_year"] + case.get("delay", False) * P["delay_years"]
    surviving = SURVIVING[key]
    installed = qualified = 0
    principal = 0
    annual_bill_savings = payment_schedule = 0
    loan_annuity = T["real_loan_rate"] / (1 - (1 + T["real_loan_rate"])**-T["loan_term_years"])
    output = []
    for index, planned_fraction in enumerate(curve):
        year = T["first_year"] + index
        physically_qualified = year >= robot_year
        ramp_delayed = P["robot_ops_year"] <= year < robot_year
        sector_mix = 1.0 if high else design["scope_multiplier"]
        attempted = surviving * planned_fraction * case["coverage_scale"] * sector_mix
        if ramp_delayed:
            attempted *= 1 - P["lost_delivery_capacity_share"]
        attempted = min(surviving - installed, round(attempted))
        staff_hours_per_building = design["robot_supported_hours" if physically_qualified else "staffed_hours"]
        tail = A["late_stock_complexity"]
        penetration_middle = (installed + 0.5 * attempted) / surviving
        relative_tail = max(0, penetration_middle - tail["start_at_type_penetration"]) / (1 - tail["start_at_type_penetration"])
        staff_hours_per_building *= 1 + relative_tail * tail["direct_hours_maximum_premium"]
        nonlabor = design["invoice_nonlabor"] * (1 + relative_tail * tail["nonlabor_maximum_premium"])
        officer_cost = case["cost"] * (nonlabor + staff_hours_per_building * buyer["direct_labor_hour"])
        verification = min(1, design["robot_verified_yield" if physically_qualified else "staffed_verified_yield"] + case["yield_add"])
        assumed_bill_gain = max(0, design["measured_energy_savings"] + case["energy_add"])
        minimum_energy = G["partial_min_eui_gain"] if offer == "partial" else G["integrated_min_eui_gain"]
        achieved = round(attempted * verification) if assumed_bill_gain >= minimum_energy else 0
        installed += attempted
        qualified += achieved
        project_invoices = attempted * officer_cost
        grant_fraction = max(0, design["grant_share"] + case["grant_add"])
        public_grants = grant_fraction * project_invoices
        new_private_credit = (project_invoices - public_grants) * P["owner_debt_fraction_of_project_after_grant"]
        upfront_owner = project_invoices - public_grants - new_private_credit
        support = attempted * P["oversight_per_attempt"] * case["cost"]
        repaid = max(0, payment_schedule - principal * T["real_loan_rate"])
        principal = principal - repaid + new_private_credit
        annual_service_payments = payment_schedule
        payment_schedule += new_private_credit * loan_annuity
        annual_bill_savings += achieved * buyer["reference_kwh_equivalent_annual"] * assumed_bill_gain * buyer["energy_price_per_kwh_equivalent"]
        assert 0 <= qualified <= installed <= surviving
        assert abs(project_invoices - (public_grants + new_private_credit + upfront_owner)) < 0.01
        output.append({
            "offer": offer, "case": case_name, "stratum": key, "year": year, "surviving_2026_cohort": surviving,
            "attempted_unique_installations": attempted, "modeled_qualified_buildings_added": achieved,
            "installed_unique_cumulative": installed, "qualified_cumulative": qualified,
            "verified_coverage_scenario_share": round(qualified / surviving, 8),
            "total_direct_field_hours": round(attempted * staff_hours_per_building),
            "staffed_or_robot_supported_hours_per_attempt": round(staff_hours_per_building, 4),
            "robot_support_assumed": int(physically_qualified), "project_price_per_attempt": round(officer_cost),
            "gross_work_invoices": round(project_invoices), "public_grant": round(public_grants),
            "owner_cash_at_close": round(upfront_owner), "new_private_credit_draw": round(new_private_credit),
            "private_credit_outstanding": round(principal), "annual_private_debt_service": round(annual_service_payments),
            "next_year_debt_service_without_more_lending": round(payment_schedule),
            "provider_audit_and_delivery": round(support), "modeled_steady_annual_energy_bill_savings": round(annual_bill_savings)
        })
    return output


def audit_plan(row):
    p, threshold = row["verified_coverage_scenario_share"], G["high_integrated_share"]
    z = P["one_sided_z_95"]
    effective = ceil(z*z*p*(1-p)/(p-threshold)**2) if p > threshold else None
    interviews = ceil(effective * P["standard_audit_design_effect"] / P["standard_audit_response_rate"]) if effective is not None else None
    return {
        "stratum": row["stratum"], "hypothetical_coverage": p, "target_lower_limit": threshold,
        "approximate_independent_observations": effective, "gross_draw_with_design_effect_and_response": interviews
    }


def meter_fixture():
    for row in A["meter_fixture"]:
        gross = row["grid_delivered_kwh_eq"] + row["site_solar_generation"] - row["exports"] + row["other_delivered_fuels"] - row["net_storage_increase"]
        initial = row["pre_adjusted_kwh_eq"]
        saved = (initial - gross) / initial if initial else None
        outcome = (
            "unresolved" if saved is None
            else "pass" if saved >= G["integrated_min_eui_gain"] and row["integrated_functions"] >= 2 and row["machine_access"] and row["comfort_work"]
            else "fail"
        )
        yield {**row, "adjusted_gross_kwh_eq": gross, "adjusted_eui_saving_fraction_same_area": round(saved, 6) if saved is not None else None,
               "integrated_measurement_outcome": outcome, "data_kind": "synthetic"}


def main():
    fund = []
    strata = []
    sample = []
    lines = [
        "# E-149 replay", "", "Real 2026 USD. Stock is a fixed modeled 2026 cohort surviving in active use in 2036. Qualified counts are scenario requirements and assumed yield, not verified national retrofit data.", "",
        "| Offer | Case | 2036 verified-share scenario | 2036 unique jobs | Direct FTE equiv. | 2036 invested $bn | Ten-year public PV $bn | Outstanding private principal $bn |",
        "|---|---|---:|---:|---:|---:|---:|---:|"
    ]
    for offer in A["offers"]:
        for case in CASES:
            runs = [cohort(offer, case, key) for key in A["strata"]]
            for run in runs:
                strata.extend(run)
            pv_public = pv_all = cumulative_investment = 0
            for index, both in enumerate(zip(*runs, strict=True), start=1):
                year = both[0]["year"]
                qualifying = sum(row["qualified_cumulative"] for row in both)
                lowest = min(row["verified_coverage_scenario_share"] for row in both)
                public_admin = P["fixed_yearly_oversight"] + (P["pre_work_setup"] if index == 1 else 0)
                delivery = sum(row["provider_audit_and_delivery"] for row in both) + public_admin
                fiscal_year = sum(row["public_grant"] for row in both) + delivery
                investing = sum(row["gross_work_invoices"] for row in both)
                cumulative_investment += investing
                pv_public += fiscal_year / (1 + T["real_discount"])**index
                pv_all += (investing + delivery) / (1 + T["real_discount"])**index
                item = {
                    "offer": offer, "case": case, "year": year, "fixed_stock_survivors": TOTAL_STOCK,
                    "original_unique_installations": sum(row["attempted_unique_installations"] for row in both),
                    "qualified_buildings_cumulative": qualifying, "national_coverage": round(qualifying / TOTAL_STOCK, 8),
                    "minimum_stratum_coverage": round(lowest, 8), "meets_scope_90_share": int(lowest >= G["high_integrated_share"]),
                    "meets_integrated_90": int(offer == "integrated" and lowest >= G["high_integrated_share"]),
                    "gross_annual_project_investment": investing, "cumulative_gross_investment": cumulative_investment, "public_grants_and_delivery": fiscal_year,
                    "annual_delivery_admin_and_audit": delivery,
                    "public_cost_pv_through_year": round(pv_public), "total_deployment_pv_through_year": round(pv_all),
                    "private_loan_balance": sum(row["private_credit_outstanding"] for row in both),
                    "current_private_debt_service": sum(row["annual_private_debt_service"] for row in both),
                    "next_year_debt_service_without_more_lending": sum(row["next_year_debt_service_without_more_lending"] for row in both),
                    "yearly_modeled_energy_bill_saving": sum(row["modeled_steady_annual_energy_bill_savings"] for row in both),
                    "annual_direct_technical_fte_equivalent": round(sum(row["total_direct_field_hours"] for row in both) / T["direct_staff_productive_hours"])
                }
                for threshold in G["reported_thresholds"]:
                    item[f"passes_same_scope_{round(threshold*100)}pct"] = int(lowest >= threshold)
                fund.append(item)
            assert year == G["target_year"]
            if case == "depicted_high" and offer == "integrated":
                assert item["meets_integrated_90"] == 1
                sample.extend(audit_plan(row) for row in both)
                scope_high = both
            status = f"{item['national_coverage']:.2%} / {item['minimum_stratum_coverage']:.2%} min"
            lines.append(f"| {offer} | {case} | {status} | {item['original_unique_installations']:,} | "
                         f"{item['annual_direct_technical_fte_equivalent']:,} | {item['gross_annual_project_investment']/1e9:.2f} | "
                         f"{item['public_cost_pv_through_year']/1e9:.2f} | {item['private_loan_balance']/1e9:.2f} |")
    market = A["market"]
    replacement_channels = sum(SURVIVING[key] * market[f"annual_trigger_fraction_{key}"] for key in SURVIVING)
    high_expected = next(row for row in fund if row["offer"] == "integrated" and row["case"] == "depicted_high" and row["year"] == G["target_year"])
    strict = A["strict_variant"]
    min_strict = min(row["verified_coverage_scenario_share"] * strict[f"{row['stratum']}_site_ready_share"] for row in scope_high)
    strict_additional_spend = sum(ceil(0.90 * SURVIVING[key]) * strict[f"{key}_extra_capex"] for key in SURVIVING)
    lines.extend([
        "", f"Recorded stock proxy: {TOTAL_STOCK:,} active survivors, requiring at least {ceil(TOTAL_STOCK * G['high_integrated_share']):,} verified buildings nationally "
        "and 90% in each operating stratum.",
        "", f"Modeled repair and renewal trigger envelope is {replacement_channels:,.0f} candidate structures per year. "
        f"Screening at {market['initial_eligible_financed_share']:.0%} gives {replacement_channels * market['initial_eligible_financed_share']:,.0f} first-wave candidates.",
        "", f"High integrated targets {high_expected['qualified_buildings_cumulative']:,} modeled accepted buildings. Its 2036 simulated utility savings are "
        f"${high_expected['yearly_modeled_energy_bill_saving']/1e9:.1f}bn per steady year versus "
        f"${high_expected['next_year_debt_service_without_more_lending']/1e9:.1f}bn in next-year private debt service on the existing balance. "
        "Bill savings are a scenario and do not establish financing eligibility.",
        "", f"Assumed suitable solar and concealed-dock sites leave the strict high at {min_strict:.1%} in its limiting stratum. "
        f"Equipping 90% of both strata in that variant would add about ${strict_additional_spend/1e12:.2f}tn in gross asset work at stated unit prices, "
        "conditional on site eligibility and even before an extra-observation budget.",
        "", "The sample planning file is an indicative normal-bound calculation. A real survey needs stratified design, before/after validation, design weights and separate nonresponse analysis.", ""
    ])
    write_rows(HERE / "projections/annual.csv", fund)
    write_rows(HERE / "projections/strata.csv", strata)
    write_rows(HERE / "projections/audit_sample_plan.csv", sample)
    write_rows(HERE / "projections/energy_fixture.csv", list(meter_fixture()))
    (HERE / "projections/summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
