#!/usr/bin/env python3
"""Replay independent wearable evidence, delivered cohorts and manufacturing finance."""

import json
from math import ceil
from pathlib import Path
import sys

from clinical import analyze_clinical, assay_rows, pregnancy, wearer_intervals

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def completed_unique(new, retained, plan):
    active = new + retained
    first = round(active * plan["first_success"])
    retries = round((active - first) * plan["retry_share"])
    recoveries = round(retries * plan["retry_success"])
    return first, retries, recoveries


def next_target(plan, high_target):
    first, _, restored = completed_unique(plan["new_users"][0], 0, plan)
    retained = round((first + restored) * (1 - plan["churn"]))
    left, right = 0, ceil(high_target * 1.5)
    while left < right:
        midpoint = (left + right) // 2
        first, _, recovered = completed_unique(midpoint, retained, plan)
        if first + recovered >= high_target:
            right = midpoint
        else:
            left = midpoint + 1
    return left


def cohorts(new, retained, plan, reserve):
    active = new + retained
    first, retries, recovered = completed_unique(new, retained, plan)
    paid_intervals = active * plan["supported_intervals_before_failures"]
    replacement_units = retries + ceil(paid_intervals * reserve)
    qualified = round((first+recovered)*plan.get("auditable_spot_course_share",1))
    return {"active_starts":active,"first_completed_users":first,"retry_starts":retries,"retry_added_users":recovered,
            "qualified_users":qualified,"billed_patch_equivalents":paid_intervals,"replacement_unit_reserve":replacement_units,
            "accepted_patch_equivalents":paid_intervals+replacement_units}


def commercial(config, name, plan, technical):
    money = config["finance"]
    setup_path = money["prelaunch_rnd"][plan["rnd"]]
    market = money["addressable"][plan["form"]]
    launch = plan["launch"]
    csum, nv, peak = 0, 0, 0
    wc, prior_domestic, prior_export = 0, 0, 0
    for year in range(money["model_launch_earliest"], launch+10):
        age = year-launch
        export_new = round(plan["new_users"][age] * plan["export_share"]) if year>=plan["export_open"] and age>=0 else 0
        requested_us = round(plan["new_users"][age]*plan.get("demand_multiplier",1)) if age>=0 else 0
        requested_export = round(export_new * plan.get("demand_multiplier",1))
        reachable = min(market["us_tam"], round(market["us_sam"] *
            (1 + money["reachable_market_expansion_after_2036"]) ** max(0,year-2036)))
        retained_us = min(reachable, round(prior_domestic*(1-plan["churn"])))
        retained_export = min(market["export_sam"], round(prior_export*(1-plan["churn"])))
        new_users = min(requested_us, reachable-retained_us)
        new_export = min(requested_export, market["export_sam"]-retained_export)
        dom = cohorts(new_users,retained_us,plan,money["packaging_reserve_patches_share"])
        export = cohorts(new_export,retained_export,plan,money["packaging_reserve_patches_share"])
        prior_domestic,prior_export = (dom["qualified_users"],export["qualified_users"])
        accepted = dom["accepted_patch_equivalents"]+export["accepted_patch_equivalents"]
        automated = year>=plan["automate"]
        yield_rate = plan["yield_automated"] if automated else plan["yield_staffed"]
        pilot_starts = ceil(accepted/yield_rate)
        plant = plan["plant_cost"] * (money["automated_cost_factor"] if automated else 1.0)
        pass_price = plan["price"] * plan.get("price_multiplier",1)
        if plan["form"]=="split":
            billing_units = dom["active_starts"]
            export_billing = export["active_starts"]
        else:
            billing_units = dom["billed_patch_equivalents"]
            export_billing = export["billed_patch_equivalents"]
        us_revenue = billing_units * pass_price * (1-plan["holdbacks"])
        foreign_revenue = export_billing * pass_price * money["export_price_factor"] * (1-plan["holdbacks"])
        revenue = round(us_revenue + foreign_revenue)
        cogs = round(pilot_starts*plant + accepted*plan["landed"])
        support = (dom["active_starts"]+export["active_starts"])*plan["support"]
        spot_care = (dom["active_starts"]+export["active_starts"])*plan.get("spot_care_per_course",0)
        acquisition = (new_users+new_export)*plan["new_acquisition"]
        fixed = round(plan["fixed"]*(1+money["annual_fixed_growth"])**age) if age>=0 else 0
        rnd = setup_path[year-money["model_launch_earliest"]] if year-money["model_launch_earliest"]<len(setup_path) else 0
        capex = round(plan["tooling"] * (1.0 if age==0 else 1.24 if age==3 else 0.25 if age>0 else 0))
        next_wc = round(revenue*money["working_capital_fraction"])
        flow = revenue-cogs-support-spot_care-acquisition-fixed-rnd-capex-(next_wc-wc)
        csum += flow
        nv += flow/(1+money["discount"])**(year-money["model_launch_earliest"]+1)
        peak = max(peak,-csum)
        wc=next_wc
        yield {"case":name,"year":year,"product":plan["form"],"operating_year":max(0,age+1),
               "regulatory_scope_at_sale":not new_users or technical["lawful_scope"] and technical["authorization_year"]<=year,
               "us_new_starts":new_users,"us_addressable_slots":reachable,"us_active_starts":dom["active_starts"],"us_first_success":dom["first_completed_users"],
               "us_retry_starts":dom["retry_starts"],"us_retry_added_unique_users":dom["retry_added_users"],
               "us_qualified_users":prior_domestic,"export_qualified_users":prior_export,
               "billable_us_units_or_service_episodes":billing_units,
               "allowed_us_patch_equivalents":dom["billed_patch_equivalents"],"replacement_and_sample_reserve":dom["replacement_unit_reserve"]+export["replacement_unit_reserve"],
               "accepted_patch_equivalents":accepted,"factory_starts":pilot_starts,"factory_yield":yield_rate,
               "qualified_automation":automated,"revenue_us":round(us_revenue),"revenue_export":round(foreign_revenue),
               "revenue_total":revenue,"sensor_cogs":cogs,"participant_support":support,"spot_care_cost":spot_care,"patient_acquisition":acquisition,
               "fixed_operations":fixed,"research_and_validation":rnd,"capital_outlay":capex,"closing_working_capital":next_wc,
               "annual_cash":flow,"cumulative_cash":csum,"discounted_cash":round(nv),"highest_financing_need":peak}


def score(limits, product, use, divisions, comparison=False):
    clinical = product["external_assay_evidence"]
    sufficient = use>=limits["unique_us_users"] and divisions>=limits["divisions"]
    if not all((product["lawful_at_2036_for_all_claims"],product["wear_evidence"],sufficient)) or clinical=="below":
        return "below"
    if comparison and not product["target_geometry"]:
        return "below"
    return clinical


def rank_worlds(config, devices, summary):
    users = {r["case"]:r["us_qualified_users"] for r in summary}
    default_dual = users["central"]
    alt_split = users["base"]
    triple_sub = users["shallow"]
    high = users["depicted_high"]
    trials = [
        ("base", "base_intact_development",0,0,0,0,0),
        ("base_with_split", "base_intact_development",0,0,0,alt_split,0),
        ("central", "central_intact_development",0,0,default_dual,alt_split,0),
        ("shallow_leads", "same_geometry_breach",triple_sub,4,default_dual,alt_split,0),
        ("depicted_high","intact_high",high,4,default_dual,alt_split,0),
        ("high_volume","intact_high",users["high_volume"],4,default_dual,alt_split,0),
        ("intact_dual_only","calf_dual",high,4,default_dual,alt_split,high),
        ("shipment_proxy","intact_high",0,4,default_dual,alt_split,0),
        ("two_divisions","intact_high",high,2,default_dual,alt_split,0),
    ]
    stressed = ("uncertain_accuracy","missing_ketone","slow_timely_display","retrospective_alignment","joint_shortfall",
                "long_motion_gap","incorrect_site","adult_scope_transferred","unapproved_third","six_day_wear")
    trials.extend((f"high_{name}",name,high,4,default_dual,alt_split,0) for name in stressed)
    for name, variant, attempts, divisions, dual_users, split_users, calf_dual_users in trials:
        p=devices[variant]
        limits=config["thresholds"]
        scoped = score(limits,p,attempts,divisions,True)
        whole = scoped if p["intact_skin"] and p["channels"]==3 else "below"
        shallow = scoped if not p["intact_skin"] and p["channels"]==3 else "below"
        dual = score(limits,devices["dual"],dual_users,4)
        split = score(limits,devices["split"],split_users,4) if devices["split"]["clinician_directed_spot_complement"] else "below"
        intact_dual = score(limits,devices["calf_dual"],calf_dual_users,divisions,True)
        ranking = (("strict",whole),("shallow",shallow),("ordinary_dual",dual),("split_service",split))
        leading = next((label for label,status in ranking if status=="passes"),"remaining")
        if whole=="unresolved":
            leading="strict_unresolved_with_"+leading
        yield {"case":name,"primary_candidate":variant,"verified_primary_us_users":attempts,"primary_us_divisions":divisions,
               "strict":whole,"shallow":shallow,"ordinary_dual":dual,"ordinary_dual_us_users":dual_users,"split_service":split,
               "split_service_us_users":split_users,"intact_dual_sensitivity":intact_dual,
               "strict_100k_sensitivity":whole if attempts>=config["thresholds"]["large_sensitivity_users"] else "below",
               "highest_demonstrated_outcome":leading}


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    metrics, assay_checks, wears = {}, [], []
    for name, changes in config["clinical"].items():
        plan={**config["clinical_premise"],**changes}
        attempts=list(wearer_intervals(config,name,plan))
        assay=list(assay_rows(config,name,plan))
        metrics[name]=analyze_clinical(config,name,plan,assay,attempts)
        assay_checks.extend(assay)
        wears.extend(attempts)
    for name, plan in config["uptake"].items():
        plan["rnd"]=name
    high=config["uptake"]["depicted_high"]
    high["new_users"][1]=next_target(high,config["finance"]["high_whole_year_users"])
    names={"high_staffed":{**high,"automate":2045},
           "high_payer_pressure":{**high,"price_multiplier":.83,"demand_multiplier":.72},
           "high_volume":{**high,"new_users":high["new_users"].copy()}}
    names["high_volume"]["new_users"][1]=next_target(high,config["thresholds"]["large_sensitivity_users"])
    for year_idx in range(2,len(high["new_users"])):
        names["high_volume"]["new_users"][year_idx]=max(high["new_users"][year_idx],
                                                     round(names["high_volume"]["new_users"][1]*1.22**(year_idx-1)))
    annual, summary = [], []
    for name, plan in {**config["uptake"],**names}.items():
        ledger=list(commercial(config,name,plan,metrics[plan["form"]]))
        annual.extend(ledger)
        point=next(r for r in ledger if r["year"]==2036)
        terminal=ledger[-1]
        summary.append({**point,"last_operating_year":terminal["year"],"ten_year_discounted_cash":terminal["discounted_cash"],
                        "ten_year_peak_financing_need":terminal["highest_financing_need"]})
    world=list(rank_worlds(config,metrics,summary))
    high_users=config["finance"]["high_whole_year_users"]
    regions=[]
    for index, (division, ratio) in enumerate(zip(("New England","Middle Atlantic","South Atlantic","Pacific"),
                         config["finance"]["domestic_target_divisions"],strict=True),1):
        assigned=round(high_users*ratio) if index<4 else high_users-sum(r["verified_distinct_users"] for r in regions)
        regions.append({"case":"depicted_high","us_census_division":division,"verified_distinct_users":assigned})
    for name, rows in {"clinical_gates":list(metrics.values()),"assay_checks":assay_checks,"wear_intervals":wears,
                       "market_gates":world,"high_division_allocation":regions,"pregnancy_alert":list(pregnancy(config)),
                       "cash_annual":annual,"cash_summary":summary}.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in world:
        print(row["case"],row["verified_primary_us_users"],row["strict"],row["highest_demonstrated_outcome"])


if __name__=="__main__":
    main()
