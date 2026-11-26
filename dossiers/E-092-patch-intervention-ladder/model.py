#!/usr/bin/env python3
"""Replay consent, clinical evidence, qualified service months and program cash."""

import json
from math import ceil, sqrt
from pathlib import Path
import sys

from evidence_model import authority_cases, enrollment, solve_invites, trial_cases

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows


def rollout_cases(config):
    opts=config["rollout"]
    goal=solve_invites(config,opts["cohort_base"])
    trials,regional=[],[]
    for name, options in opts["cases"].items():
        plan={**opts["cohort_base"],**options}
        invitations=plan.get("invitations",round(goal*plan.get("invitations_factor",1)))
        counts={region:[0,0,0,0,0] for region in opts["regions"]}
        for region,started,completed,intended,observed in enrollment(config,plan,invitations):
            row=counts[region]
            for i,value in enumerate((1,started,completed,intended,observed)):
                row[i]+=value
        for k,v in counts.items():
            regional.append(dict(zip(("case","division","invitations","active_starts","completed_ordinary_users",
                                      "physically_worn_days","observed_days"),(name,k,*v),strict=True)))
        invited, active, uses, worn, seen=(sum(v[i] for v in counts.values()) for i in range(5))
        reported_regions=sum(v[2]>0 for v in counts.values())
        handoff_done,handoff_events=plan["completed_human_handoff"]
        p=handoff_done/handoff_events
        window_margin=1.6448536269514722*sqrt(p*(1-p)/handoff_events)
        # The 85% lower bound is a planning target for the declared response window.
        human_path=plan["documented_human_path"] and p-window_margin>=.85
        meets_scale=(plan["matched_legal_scope"] and uses>=config["thresholds"]["minimum_users"]
                     and reported_regions>=config["thresholds"]["minimum_divisions"])
        trials.append({"case":name,"invitations":invited,"active_starts":active,"ordinary_users_with_complete_month":uses,
                       "incomplete_starts_in_audit":active-uses,"qualified_census_divisions":reported_regions,
                       "intended_days_from_all_starts":active*config["thresholds"]["minimum_days"],
                       "physically_worn_days":worn,"observed_days":seen,"network_or_monitoring_gap_days_during_wear":worn-seen,
                       "independently_audited_alert_handoffs":handoff_events,"timely_completed_human_handoffs":handoff_done,
                       "timely_handoff_lower95":round(p-window_margin,7),"human_path_gate":human_path,
                       "lawful_scope":plan["matched_legal_scope"],"verified_scale_gate":meets_scale})
    return trials,regional


def score_worlds(trials,rollouts):
    contrasts=[
        ("base","integrated_high","base_alert","alert",False,True),
        ("central","integrated_high","central_alert","alert",False,True),
        ("specialized_hybrid","hybrid","hybrid","hybrid",True,True),
        ("depicted_high","integrated_high","depicted_high","calf",True,True),
        ("qualification_delay","integrated_high","qualified_hardware_delay","calf",True,True),
        ("payer_stress","integrated_high","payer_stress","calf",True,True),
        ("no_patient_agency","integrated_high","depicted_high","calf",False,True),
        ("limited_geography","integrated_high","two_divisions","calf",True,True),
        ("preapproval_trial_counted","integrated_high","substituted_trial_recruits","calf",True,True),
        ("unsupported_shipments","integrated_high","starts_only","calf",True,True),
        ("partly_authorized","integrated_high","limited_approval","calf",True,True),
        ("unanswered_remote_alert","integrated_high","remote_no_handoff","alert",False,True),
        ("unrelated_nonpharmacological","integrated_high","depicted_high","other",False,True),
    ]
    reserved={"integrated_high","hybrid"}
    contrasts.extend((name,name,"depicted_high","calf",True,True) for name in trials if name not in reserved)
    for world, clinical, rollout, form, permission, fallback in contrasts:
        use=rollouts[rollout]
        trial=trials[clinical]
        scale=use["verified_scale_gate"]
        trial_status=trial["trial_gate"]
        acute=trial_status if form in {"calf","hybrid"} and permission and scale else "below"
        integrated=acute if form=="calf" else "below"
        separate=acute if form=="hybrid" else "below"
        evaluated_alert=use if form=="alert" else rollouts["central_alert"]
        human=fallback and evaluated_alert["verified_scale_gate"] and evaluated_alert["human_path_gate"]
        priority=(("integrated",integrated=="passes"),("separate_actuator",separate=="passes"),("alert_and_human",human))
        highest=next((label for label,status in priority if status),"remaining")
        if "unresolved" in (integrated,separate):
            highest="higher_route_unresolved_with_"+highest
        yield {"world":world,"place_and_form":form,"trial_fixture":clinical,"use_fixture":rollout,"ordinary_users":use["ordinary_users_with_complete_month"],
               "trial_gate":trial_status,"actual_consent_ladder_assumed_verified":permission,"integrated":integrated,
               "separate_actuator":separate,"alert_and_human":human,"highest_supported_path":highest}


def product_cash(settings,name,plan,target):
    first=settings["first_year"]
    launch=plan["start"]
    domestic,foreign,wc,cumulative,discounted,peak=0,0,0,0,0,0
    for year in range(first,launch+10):
        age=year-launch
        market=min(plan["us_tam"],round(plan["us_sam"]*(1+settings["addressability_growth"])**max(0,year-2036)))
        retained=min(market,round(domestic*plan["retention"]))
        external_retained=min(plan["export_sam"],round(foreign*plan["retention"]))
        desired=target-retained if year==2036 else round(plan["planned_new"][age]*plan.get("later_demand",1)) if age>=0 else 0
        new=min(max(0,desired),market-retained)
        external_new=min(round(new*plan["export_fraction"]),plan["export_sam"]-external_retained) if year>=plan["export_start"] else 0
        domestic=retained+new
        foreign=external_retained+external_new
        months=plan["launch_months"] if age==0 else plan["service_months"]
        patient_months=domestic*months
        foreign_months=foreign*months
        total_months=patient_months+foreign_months
        spares=ceil(total_months*settings["stock_loss"])
        accepted=total_months+spares
        automatic=year>=plan["automation"]
        supplier_yield=plan["auto_yield"] if automatic else plan["supplier_yield"]
        starts=ceil(accepted/supplier_yield)
        parts=plan["parts"]*(settings["automation_parts_factor"] if automatic else 1)
        direct_parts=round(starts*parts+accepted*plan["landed_cost"])
        repair_kits=ceil((retained+external_retained)*.065) if plan["single_kit_cost"] else 0
        reusable=(new+external_new+repair_kits)*plan["single_kit_cost"]
        staff=round(total_months*(plan["clinical_month_cost"]+plan.get("staff_stress",0)))
        support=total_months*plan["support_month_cost"]
        acquisition=(new+external_new)*plan["acquire"]
        factor=(1-plan["withhold"])*plan.get("price_multiplier",1)
        us_sales=(patient_months*plan["price_month"]+new*plan["single_kit_amount"])*factor
        ext_sales=(foreign_months*plan["price_month"]+external_new*plan["single_kit_amount"])*factor*settings["export_price_ratio"]
        revenue=round(us_sales+ext_sales)
        fixed=round(plan["year1_opex"]*1.05**age) if age>=0 else 0
        rd=plan["clinical_cost"][year-first] if year-first<len(plan["clinical_cost"]) else 0
        capital=round(plan["initial_tooling"]*(1 if age==0 else 1.15 if age==3 else .24 if age>0 else 0))
        next_wc=round(settings["working_capital"]*revenue)
        annual_cash=revenue-direct_parts-reusable-staff-support-acquisition-fixed-rd-capital-(next_wc-wc)
        wc=next_wc
        cumulative+=annual_cash
        peak=max(peak,-cumulative)
        discounted+=annual_cash/(1+settings["discount"])**(year-first+1)
        yield {"case":name,"year":year,"operating_year":max(age+1,0),"us_reachable":market,"us_enrolled_supported":domestic,
               "us_new_users":new,"non_us_supported":foreign,"us_billed_months":patient_months,"non_us_billed_months":foreign_months,
               "reserve_month_equivalents":spares,"accepted_month_equivalents":accepted,"manufacturing_starts_month_equivalents":starts,
               "qualified_automation":automatic,"production_yield":supplier_yield,"warranty_kits":repair_kits,
               "net_us_sales":round(us_sales),"net_export_sales":round(ext_sales),"net_sales":revenue,
               "parts_and_landing":direct_parts,"reusable_kits":reusable,"committed_clinical_staff":staff,"support_cost":support,
               "acquisition":acquisition,"fixed_cash":fixed,"development_and_validation":rd,"tooling_and_capex":capital,
               "working_capital":wc,"annual_cash":annual_cash,"cumulative_cash":cumulative,"cumulative_npv":round(discounted),"peak_cash_need":peak}


def vendor_cases(config):
    term,product=config["term"],config["offer"]
    date=2036-term["first_year"]+1
    annual,summaries=[],[]
    for name,plan in config["cases"].items():
        main,ext=plan_account_sales(product,plan,date,robotics_delay=name=="robotics_delay")
        rows=list(simulate(term,product,plan,main,ext))
        annual.extend({"case":name,**row} for row in rows)
        summaries.append({"case":name,**rows[date-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                          "ten_year_peak_cash_need":rows[-1]["peak_cash_deficit"]})
    return annual,summaries


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    clinical={row["case"]:row for row in trial_cases(config)}
    authority=list(authority_cases(config))
    enrollments,regions=rollout_cases(config)
    uptake={r["case"]:r for r in enrollments}
    results=list(score_worlds(clinical,uptake))
    offers=config["finance"]["plans"]
    high=offers["depicted_high"]
    offers={**offers,
            "high_staffed":{**high,"automation":2046},
            "high_payer_stress":{**high,"cohort":"payer_stress","price_multiplier":.82,"later_demand":.63},
            "delayed_qualification":{**high,"cohort":"qualified_hardware_delay","automation":2039,"later_demand":.82},
            "central_response_cost":{**offers["central_alert"],"staff_stress":16},
            "central_shared_provider":{**offers["central_alert"],"year1_opex":1320000,"price_month":144,"initial_tooling":675000}}
    annual,financial=[],[]
    for name,plan in offers.items():
        cohort=uptake[plan["cohort"]]
        rows=list(product_cash(config["finance"],name,plan,cohort["active_starts"]))
        annual.extend(rows)
        at=next(r for r in rows if r["year"]==2036)
        financial.append({**at,"qualified_ordinary_users_2036":cohort["ordinary_users_with_complete_month"],
                          "operating_horizon_end":rows[-1]["year"],"ten_year_npv":rows[-1]["cumulative_npv"],
                          "ten_year_peak_funding":rows[-1]["peak_cash_need"]})
    service,vendor=vendor_cases(config["finance"]["vendor"])
    for file, rows in {"authority_cases":authority,"clinical_trials":list(clinical.values()),"rollout":enrollments,"divisions":regions,
                       "world_gates":results,"cash_annual":annual,"cash_summary":financial,"service_annual":service,
                       "service_summary":vendor}.items():
        write_rows(HERE/"projections"/f"{file}.csv",rows)
    for row in results:
        print(row["world"],row["ordinary_users"],row["integrated"],row["highest_supported_path"])


if __name__=="__main__":
    main()
