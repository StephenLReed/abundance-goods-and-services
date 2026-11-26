"""Replay E-105 acre transactions, lease cash timing and land-service revenues."""

import argparse
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def land_cash(cfg, label, variant, offer, case):
    term = cfg["term"]
    calendar = cfg["calendar"]
    delay = cfg["robotics_delay"]
    plan = "depicted" if variant.startswith("depicted") else "central"
    cohorts = []
    held = activated = working = 0
    spend = spends_pv = 0
    supplier_npv = supplier_cash = -offer["service_startup"] * case["service_cost"]
    peak_supplier = -supplier_cash
    opens = calendar[plan + "_controlled_new"]
    starts = calendar[plan + "_activated_new"]
    for i, (controls, activations) in enumerate(zip(opens, starts, strict=True), 1):
        year = term["first_year"] + i - 1
        affected = variant.endswith("robotics_delay") and delay["first_year"] <= year < delay["first_year"] + delay["duration_years"]
        new = round(controls * case["scale"])
        held += new
        activate = round(activations * case["scale"] * offer["activation_multiplier"] *
                         (delay["activation_fraction"] if affected else 1))
        if activated + activate > held:
            raise ValueError("Ground rent cannot activate more active acreage than the project controls.")
        share_year = calendar["target_year_new_acres_rent_fraction"] if year == cfg["target_year"] else 1
        nominal = sum(
            amount * offer["new_rent_nominal_per_acre"] * (1 + offer["annual_nominal_escalation"]) ** (year - start)
            for start, amount in cohorts
        )
        nominal += activate * share_year * offer["new_rent_nominal_per_acre"]
        nominal *= case["rent_rate"]
        real_rent = nominal / (1 + term["inflation"]) ** (year - 2026)
        option_acre_years = held - activated - activate * share_year
        premium = option_acre_years * offer["option_fee_real_per_acre"] * case["rent_rate"]
        purchase = new * offer["surface_purchase_real_per_acre"] * case["purchase_rate"]
        activated += activate
        cohorts.append((year, activate))
        admin = held * offer["held_admin_real_per_acre"] * case["service_cost"]
        contractor_fees = (new * offer["service_closing_fee_per_acre"] + held * offer["service_support_fee_per_acre_year"]) * case["service_fee"]
        land_spend = real_rent + premium + purchase + admin + contractor_fees
        spend += land_spend
        discount_factor = (1 + term["discount_rate_real"]) ** i
        spends_pv += land_spend / discount_factor
        field = new * offer["service_field_cost_per_new_acre"] * (1 + delay["survey_cost_addition"] if affected else 1)
        contractor_cost = (field + held * offer["service_annual_cost_per_acre"] + offer["service_base_opex"]) * case["service_cost"]
        new_work = contractor_fees * term["service_working_capital_fraction"]
        contractor_cash = contractor_fees - contractor_cost - (new_work - working)
        working = new_work
        supplier_cash += contractor_cash
        supplier_npv += contractor_cash / discount_factor
        peak_supplier = max(peak_supplier, -supplier_cash)
        yield {
            "offer": label, "case": variant, "calendar_year": year, "controlled_acres": held,
            "activated_rent_acres": activated, "option_only_acres": held - activated if not offer["surface_purchase_real_per_acre"] else 0,
            "purchased_acres": held if offer["surface_purchase_real_per_acre"] else 0,
            "qualifying_original_term_acres": round(activated * offer["qualifying_term_acreage_share"]),
            "nominal_ground_rent": round(nominal), "ground_rent_real_2026": round(real_rent),
            "option_premiums_real": round(premium), "surface_sale_real": round(purchase),
            "landowners_real_cash": round(real_rent + premium + purchase),
            "developer_real_annual_cost": round(land_spend), "developer_real_cumulative_cost": round(spend),
            "developer_discounted_cost": round(spends_pv),
            "service_revenue_real": round(contractor_fees), "service_cost_real": round(contractor_cost),
            "service_cash_flow_real": round(contractor_cash), "service_cumulative_npv": round(supplier_npv),
            "service_peak_funding_gap": round(peak_supplier),
        }


def summary(cfg, models):
    rows = [
        "# E-105 land assembly and ten-year projections", "",
        "| Offer | Case | 2036 control / activated / owned acres | 2036 ground rent nominal / real, $m | 2036 owner total cash real, $m | Ten-year developer discounted cost, $m | Service Y10 revenue / NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for (offer, case), data in models.items():
        y = data[-1]
        rows.append(
            f"| {offer} | {case} | {y['controlled_acres']:,} / {y['activated_rent_acres']:,} / {y['purchased_acres']:,} | "
            f"{y['nominal_ground_rent'] / 1e6:.2f} / {y['ground_rent_real_2026'] / 1e6:.2f} | "
            f"{y['landowners_real_cash']/1e6:.2f} | {y['developer_discounted_cost']/1e6:.2f} | "
            f"{y['service_revenue_real']/1e6:.2f} / {y['service_cumulative_npv']/1e6:.2f} |"
        )
    high = models["active_lease", "depicted_high"][-1]
    land = high["ground_rent_real_2026"]
    energy = cfg["field"]["at_scale_sold_twh"]
    pv = cfg["field"]["at_scale_pv_dc_gw"]
    rows.extend([
        "",
        f"At the compatible {pv} GW-DC and {energy} TWh engineering denominators, "
        f"the high contractual rent has a real adder of ${land / (pv * 1e6):.2f}/kW-DC-year and "
        f"${land / (energy * 1e6):.2f}/MWh.",
        "Developer cost includes vendor fees. Do not count the same fees again when combining stakeholder perspectives.",
    ])
    return "\n".join(rows) + "\n"


def validate_high(cfg, models):
    reference = cfg["high_reference"]
    y = models["active_lease", "depicted_high"][-1]
    if not reference["minimum_acres"] <= y["controlled_acres"] <= reference["maximum_acres"]:
        raise ValueError("The high case misses common control of the literal footprint.")
    if y["activated_rent_acres"] < reference["minimum_activated_acres"]:
        raise ValueError("The high case misses activated acreage.")
    acceptable_original_term = 25 <= cfg["offers"]["active_lease"]["original_term_years"] <= 40
    if not acceptable_original_term or y["qualifying_original_term_acres"] / y["activated_rent_acres"] < reference["minimum_qualifying_original_term_share"]:
        raise ValueError("The high case misses the original-term threshold.")
    if not reference["minimum_rent_nominal"] <= y["nominal_ground_rent"] <= reference["maximum_rent_nominal"]:
        raise ValueError("The high case misses the contractual rent band.")
    staged = models["phased_option", "depicted_high"][-1]
    if min(staged["activated_rent_acres"], staged["option_only_acres"]) < 0.10 * staged["controlled_acres"]:
        raise ValueError("The staged option case lacks one of the required acreage classes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    models = {
        (label, variant): list(land_cash(cfg, label, variant, offer, case))
        for label, offer in cfg["offers"].items()
        for variant, case in cfg["cases"].items()
    }
    validate_high(cfg, models)
    write_rows(args.output / "annual.csv", [r for data in models.values() for r in data])
    (args.output / "summary.md").write_text(summary(cfg, models))


if __name__ == "__main__":
    main()
