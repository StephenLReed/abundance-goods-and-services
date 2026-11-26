#!/usr/bin/env python3
"""Replay voluntary residential coverage and first-decade funding."""

import json
import sys
from math import ceil
from pathlib import Path

from tenure import inherited, invitation_comparisons, receipt_examples, review_sites

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def public_budget(settings):
    config = settings["cost"]
    annual, summary = [], []
    for name, p in inherited(config["plans"]).items():
        rows = []
        existing_owned = 0
        for i in range(config["years"]):
            year = config["first_year"] + i
            ramp = (.18,.38,.63,.84,1,1.035,1.07,1.105,1.14,1.175)[i]
            enrolled = round(p["target_households"] * ramp)
            ready_units = 0 if p["mode"]=="portable" else ceil(enrolled/p["occupancy_target"])
            installed_needed = ready_units
            if year==2035 and p.get("opening_requirement_2035"):
                installed_needed = ceil(p["target_households"]/p["occupancy_target"])
            owned = ceil(installed_needed*p["owned_share"])
            newly_ready = max(0, owned-existing_owned) + ceil(existing_owned*config["replacement_fraction_owned"])
            existing_owned = max(owned,existing_owned)
            capital = newly_ready*config["owned_build"]*p.get("construction_multiplier",1)
            if year<p["robot_year"]:
                capital *= config["construction_cost_if_manual"]
            capital += p["initial"] * ((.48,.35,.17)[i] if i<3 else 0)
            owned_for_service = ceil(ready_units*p["owned_share"])
            leased = ready_units-owned_for_service
            facility_opex = (leased*config["lease_unit_month"]*p.get("lease_multiplier",1)
                             +owned_for_service*config["owned_operate_month"])*12
            variable_program = enrolled*sum(config[k] for k in ("food_per_household_year","clinic_per_household_year",
                                   "transport_per_household_year","activity_per_household_year","case_admin_per_household_year"))
            bridge = enrolled*p["household_bridge"]
            if p["mode"]=="portable":
                amount = settings["cases"][p["case"]]["portable_amount_real_2025"]
                bridge = enrolled*amount*12*config["price_bridge_2025_to_2026"]
                variable_program = 150*enrolled
            field = enrolled*config["robot_field_per_household_year" if year>=p["robot_year"] else "manual_field_per_household_year"]
            opex = facility_opex + variable_program + field + bridge + p["fixed"]*(1.018**i)
            appropriation = round(opex*(1+config["reserve"])+capital)
            funding = round(p["funding_at_2036"] * (.23+.77*ramp))
            rows.append({
                "path":name,"year":year,"occupied_or_recipient_households":enrolled,
                "ongoing_ready_residential_units":ready_units,"owned_ready_by_year_end":existing_owned,
                "leased_contracts_for_ongoing_service":leased,"owned_units_new_or_replaced":newly_ready,
                "housing_operations":round(facility_opex),"services_and_variable_admin":variable_program,
                "household_cash_or_verified_operating_bridge":round(bridge),"field_operations":field,
                "total_ops":round(opex),"cash_capital":round(capital),"total_needed_with_reserve":appropriation,
                "available_modeled_funding":funding,"remaining_gap":appropriation-funding,
                "cost_per_enrolled_household":round(appropriation/enrolled),
            })
        annual.extend(rows)
        y = next(r for r in rows if r["year"]==2036)
        summary.append({
            **y,"ten_year_cash":sum(r["total_needed_with_reserve"] for r in rows),
            "ten_year_gap":sum(r["remaining_gap"] for r in rows),
            "ten_year_present_cost":round(sum(r["total_needed_with_reserve"]/(1+config["real_pv"])**i
                                              for i,r in enumerate(rows,1))),
        })
    return annual, summary


def readiness(settings):
    p=settings["cost"]["plans"]["depicted_high"]
    capacity=ceil(p["target_households"]/p["occupancy_target"])
    owned=ceil(capacity*p["owned_share"])
    provision=settings["commissioning"]
    committed=0
    for year,new,leases in zip(provision["years"],provision["owned_delivery_each_year"],provision["leases_ready_cumulative"],strict=True):
        committed+=new
        yield {
            "year_to_opening":year,"occupied_household_high_target":p["target_households"],
            "total_units_required":capacity,"owned_units_required":owned,"lease_units_required":capacity-owned,
            "illustrative_verified_owned":committed,"illustrative_verified_leased":leases,
            "additional_owned":max(0,owned-committed),"additional_leased":max(0,capacity-owned-leases),
        }


def vendor(settings):
    term,offer=settings["term"],settings["offer"]
    mark=2036-term["first_year"]+1
    annual,summary=[],[]
    for name, params in settings["cases"].items():
        us,export=plan_account_sales(offer,params,mark,active_target=settings["high_target"] if name=="depicted_high" else None,
                                     robotics_delay=name=="robotics_delay")
        rows=list(simulate(term,offer,params,us,export))
        annual.extend({"case":name,**r} for r in rows)
        y,end=rows[mark-1],rows[-1]
        summary.append({
            "case":name,"domestic_active_2036":y["us_active_end"],"other_active_2036":y["non_us_active_end"],
            "revenue_2036":y["revenue_us"]+y["revenue_non_us"],"cash_2036":y["cash_flow_before_tax_debt"],
            "ten_year_npv":end["npv_including_year_zero"],"peak_cash_deficit":end["peak_cash_deficit"],
        })
    return annual,summary


def main():
    settings=json.loads((HERE/"assumptions.json").read_text())
    months,groups,sites,scores=review_sites(settings)
    public,public_summary=public_budget(settings)
    commercial,commercial_summary=vendor(settings["vendor"])
    for label,rows in {
        "original_household_months":months,"fixed_october_cohort":groups,"site_scores":sites,"source_gates":scores,
        "household_receipt_examples":list(receipt_examples(settings["fixture_basic_need_2026"])),
        "invitation_evaluation_example":list(invitation_comparisons()),
        "housing_readiness":list(readiness(settings)),"public_annual":public,"public_summary":public_summary,
        "vendor_annual":commercial,"vendor_summary":commercial_summary
    }.items():
        write_rows(HERE/"projections"/f"{label}.csv",rows)
    print("Passing full site fixtures:",", ".join(r["case"] for r in scores if r["full"]))


if __name__=="__main__":
    main()
