#!/usr/bin/env python3
"""Replay household home-care adoption, qualified episodes, costs and deployable capacity."""

import json
from math import ceil, prod
from pathlib import Path
import sys

from evidence_model import clinical_gates, encounter_receipts

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def completion_and_path_cost(plan, settings, access_factor):
    definitive = min(settings["direct_success"]*plan["completion_factor"]*access_factor,1)
    accepted_handoff = settings["handoff_share"]*settings["timely_handoff"]*plan["handoff_factor"]*access_factor
    completion = min(definitive+accepted_handoff,1)
    direct = sum(float(c) for c in settings["direct"]) * plan["direct_cost_factor"]
    live_share = plan.get("live_share_override",settings["live_share_all_starts"])
    minutes = plan.get("live_minutes_override",settings["live_minutes"])
    clinician_minutes = live_share * minutes
    clinician_cost = clinician_minutes * plan["hourly_per_minute"]
    escalation = settings["handoff_share"]*settings["immediate_escalation_cost"]
    failure = (1-completion)*settings["failure_cost"]
    return completion, direct, clinician_minutes, clinician_cost, escalation, failure


def eligible_status(evidence, fixture, pathway):
    stages = [r["evidence"] for r in evidence if r["fixture"]==fixture and r["pathway"]==pathway]
    return "below" if "below" in stages else "unresolved" if "unresolved" in stages else "passes"


def funnel(config, plan, invited, evidence):
    data = config["households"]
    paths = config["pathways"]
    suitable = {p:eligible_status(evidence,plan["clinical"],p) if plan["lawful"] and plan["minor_scored_outcomes"] else "below"
                for p in paths}
    measures = {p:{"raw_starts":0,"complete":0,"machine_step":0,"direct":0,"clinical_minutes":0,"clinical":0,
                   "escalation":0,"failure":0} for p in paths}
    known_households, possible_households = 0,0
    active_households = 0
    for level, fraction in data["access_class_shares"].items():
        quality = data["access_class_completion_factors"][level]
        for style, mix in data["bundle_shares"].items():
            if style=="none":
                continue
            enrolled = invited*fraction*mix
            selected = style.split("+")
            if plan.get("low_recovery") and "recovery" in selected:
                selected.remove("recovery")
                if selected:
                    care_mix=1
                else:
                    care_mix=0
            else:
                care_mix=1
            active_households += enrolled*care_mix
            known_path, possible_path = [], []
            for path in selected:
                spec = paths[path]
                repeat = spec["starts_per_started_home"]
                chances, direct, minutes, clinical, escalation, failure = completion_and_path_cost(plan,spec,quality)
                starts = enrolled*repeat
                m = measures[path]
                m["raw_starts"] += starts
                m["clinical_minutes"] += starts*minutes
                for key,subtotal in (("direct",direct),("clinical",clinical),("escalation",escalation),("failure",failure)):
                    m[key] += starts*subtotal
                if suitable[path]=="passes":
                    m["complete"] += starts*chances
                    m["machine_step"] += starts*chances*plan.get("no_live_completed_override",spec["no_live_completed"])
                # The allowed repeat is a distinct eligible course, with at most one repeat per route.
                household_chance = chances+(1-chances)*(repeat-1)*chances
                if suitable[path]=="passes":
                    known_path.append(household_chance)
                if suitable[path]!="below":
                    possible_path.append(household_chance)
            known_households += enrolled*(1-prod(1-p for p in known_path))
            possible_households += enrolled*(1-prod(1-p for p in possible_path))
    path_rows = []
    starts = sum(x["raw_starts"] for x in measures.values())
    all_complete = sum(x["complete"] for x in measures.values())
    resource = 0
    for path, m in measures.items():
        n = m["raw_starts"]
        subtotal = sum(m[k] for k in ("direct","clinical","escalation","failure"))+n*plan["cost_override"]
        resource += subtotal
        path_rows.append({"pathway":path,"clinical_evidence":suitable[path],"starts":round(n),"qualifying_completed":round(m["complete"]),
                          "without_live_initial_professional":round(m["machine_step"]),
                          "share_of_qualifying_completions":round(m["complete"]/all_complete,7) if all_complete else 0,
                          "direct_resource_cost":round(m["direct"]+n*plan["cost_override"]),"synchronous_clinician_cost":round(m["clinical"]),
                          "synchronous_clinician_time_minutes":round(m["clinical_minutes"]),"immediate_escalation_cost":round(m["escalation"]),
                          "failed_start_and_repeat_work_cost":round(m["failure"]),
                          "incremental_resource_cost":round(subtotal),"resource_cost_per_start":round(subtotal/n,5) if n else 0,
                          "separate_household_minutes":round(n*paths[path]["household_minutes"]),
                          "separate_downstream_cost":round(n*paths[path]["downstream"])})
    no_live = sum(m["machine_step"] for m in measures.values())/all_complete if all_complete else 0
    return path_rows, {"invited_households":invited,"households_with_starts":round(active_households),
                       "unique_qualifying_households":round(known_households),"possible_if_evidence_resolved":round(possible_households),
                       "starts":round(starts),"completed_episodes":round(all_complete),"share_without_live_professional":round(no_live,7),
                       "incremental_direct_cost":round(resource),"cost_per_start":round(resource/starts,5) if starts else 0}


def size_for_target(config, evidence):
    desired = config["limits"]["depicted_households"]
    low, high = 0, config["households"]["2036_planning"]
    while low < high:
        test=(low+high)//2
        _,out=funnel(config,config["world_base"],test,evidence)
        if out["unique_qualifying_households"]>=desired:
            high=test
        else:
            low=test+1
    return low


def adjudicate(config, name, plan, outcomes, paths):
    frame = plan.get("occupied_households",config["households"]["2036_planning"])
    rules = config["limits"]
    clinical = [p["clinical_evidence"] for p in paths]
    eligibility = ("below" if "below" in clinical or not plan["caregiver_free"] or plan["divisions"]<rules["divisions"]
                   else "unresolved" if "unresolved" in clinical else "passes")
    mix = min(x["share_of_qualifying_completions"] for x in paths)>=rules["path_min_share"]
    measures = config["pathways"]
    forms = (all(s["captures_finding"] for s in measures.values())
             and any(s["initial_disposition"] for s in measures.values()) and any(s["active_step"] for s in measures.values()))
    completion = outcomes["unique_qualifying_households"]/frame
    possible = outcomes["possible_if_evidence_resolved"]/frame
    decision = {}
    for label,percent in (("one",.01),("five",.05),("ten",rules["household_share"])):
        if eligibility=="below" or possible<percent or (eligibility=="passes" and not mix) or not forms:
            gate="below"
        else:
            gate="passes" if completion>=percent and eligibility=="passes" and mix else "unresolved"
        decision[label] = gate
    cost = outcomes["cost_per_start"]
    omitted = sum(x["failed_start_and_repeat_work_cost"] for x in paths)
    reported = (outcomes["incremental_direct_cost"]-omitted)/outcomes["starts"] if plan.get("drops_failures_from_receipts") else cost
    valid_ledger = not plan.get("drops_failures_from_receipts",False)
    machine = outcomes["share_without_live_professional"]>=rules["machine_no_live_share"]
    machine_pass = plan["role"]=="machine" and machine and valid_ledger and cost<=rules["machine_cost"]
    qualified_machine = tuple(decision[gate] if machine_pass else "below" for gate in ("one","five","ten"))
    live_clinician = not machine and plan["role"]=="clinician"
    return {"scenario":name,"model_role":plan["role"],"occupied_households":frame,**outcomes,
            "strict_coverage_share":round(completion,7),"possible_household_share":round(possible,7),"adequate_three_pathways":eligibility,
            "each_path_at_least_ten_pct":mix,"qualified_census_divisions":plan["divisions"] if outcomes["unique_qualifying_households"] else 0,
            "declared_reported_cost_per_start":round(reported,5),
            "complete_resource_ledger":valid_ledger,"machine_one_pct":qualified_machine[0],"machine_five_pct":qualified_machine[1],
            "strict_machine":qualified_machine[2],
            "clinician_60":decision["ten"] if live_clinician and valid_ledger and cost<=rules["clinician_cost"] else "below",
            "clinician_20":decision["ten"] if live_clinician and valid_ledger and cost<=rules["machine_cost"] else "below"}


def regional(config, scenario, scope, household_total):
    fractions = list(config["households"]["division_shares"].items())[:scope]
    weights = sum(share for _,share in fractions)
    running = 0
    for i,(name,share) in enumerate(fractions):
        amount = round(household_total*share/weights) if i<len(fractions)-1 else household_total-running
        running += amount
        yield {"scenario":scenario,"division":name,"planning_qualified_households":amount}


def program_cash(config, case, plan, score, clinical_paths):
    finance = config["finance"]
    start = plan["start"]
    intended = score["invited_households"]
    direct_per = score["cost_per_start"]+plan["field_premium"]
    clinical_time = sum(r["synchronous_clinician_time_minutes"] for r in clinical_paths)
    unit_kit = sum(config["pathways"][r["pathway"]]["kit"]*r["starts"] for r in clinical_paths)/score["starts"]
    quality_yield = score["completed_episodes"]/score["starts"]
    cumulative,npv,peak,wc,previous_kits = 0,0,0,0,0
    inventories=[]
    for year in range(finance["first_year"],start+finance["years"]):
        age = year-start
        year_factor = finance["yearly_growth"][year-finance["first_year"]] if age>=0 else 0
        reachable = min(plan["us_tam"],round(plan["us_sam"]*1.09**max(0,year-2036)))
        contacted = min(reachable, round(intended*year_factor))
        export = min(plan["export_sam"],round(contacted*plan["export_fraction"])) if year>=plan["distributor_first_year"] else 0
        total = contacted+export
        starts = round(score["starts"]*total/intended)
        completions = round(starts*quality_yield)
        supported_minutes = round(clinical_time*total/intended)
        desired_kits = ceil(total/plan["kit_capacity_contacts_per_year"])
        retired = inventories[-finance["lifetime"]] if len(inventories)>=finance["lifetime"] else 0
        openings = previous_kits-retired
        new = max(0,desired_kits-openings)
        inventories.append(new)
        fleet = openings+new
        previous_kits=fleet
        robotic = year>=plan["robot_year"]
        installed_unit=unit_kit*plan["kit_discount"]*(.89 if robotic else 1.0)
        kit_purchase=round(new*installed_unit)
        sales_us = (score["completed_episodes"]*contacted/intended*plan["price_episode"]+contacted*plan["availability_fee"])*(1-plan["holdback"])
        sales_export = (score["completed_episodes"]*export/intended*plan["price_episode"]+export*plan["availability_fee"])*(1-plan["holdback"])*finance["export_fee_fraction"]
        sales = round(sales_us+sales_export)
        direct = round(direct_per*starts + (0 if robotic else .55*starts))
        fixed = round(plan["fixed"]*1.044**age) if age>=0 else 0
        commissioning = round(plan["development"]/max(1,start-finance["first_year"]+1)) if year<=start else 0
        other_capital = round(plan["platform_capital"]*(1 if age==0 else .23 if age>0 else 0))
        next_wc=round(sales*finance["working_capital"])
        cash=sales-direct-fixed-kit_purchase-commissioning-other_capital-(next_wc-wc)
        wc=next_wc
        cumulative+=cash
        npv+=cash/(1+finance["discount"])**(year-finance["first_year"]+1)
        peak=max(peak,-cumulative)
        amortized=round(fleet*installed_unit/finance["lifetime"]/starts,4) if starts else 0
        yield {"case":case,"year":year,"operating_year":max(0,age+1),"us_contacted_households":contacted,"export_contacted_households":export,
               "expected_billable_completed_episodes":completions,"all_resource_episode_starts":starts,"clinician_hours":round(supported_minutes/60,2),
               "home_kit_fleet":fleet,"kits_retired":retired,"new_kits":new,"amortized_kit_cost_per_start":amortized,
               "qualified_automation":robotic,"us_cash_revenue":round(sales_us),"export_cash_revenue":round(sales_export),"cash_revenue":sales,
               "variable_care_cash":direct,"annual_fixed_cash":fixed,"kit_investment":kit_purchase,"development":commissioning,
               "platform_investment":other_capital,"working_capital":wc,"annual_cash":cash,"cumulative_cash":cumulative,
               "cash_npv":round(npv),"peak_cash_need":peak}


def vendor_cash(settings):
    term, offer = settings["term"], settings["offer"]
    at = 2036 - term["first_year"] + 1
    annual, summary = [], []
    for case, assumptions in settings["cases"].items():
        us, export = plan_account_sales(offer, assumptions, at, robotics_delay=case=="robotics_delay")
        rows = list(simulate(term, offer, assumptions, us, export))
        annual.extend({"case":case, **r} for r in rows)
        summary.append({"case":case, **rows[at-1],
                        "ten_year_npv":rows[-1]["npv_including_year_zero"], "ten_year_peak_cash":rows[-1]["peak_cash_deficit"]})
    return annual, summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    trial=list(clinical_gates(config))
    invited=size_for_target(config,trial)
    all_cases,details,divisions=[],[],[]
    scored,by_path={},{}
    for name,override in config["worlds"].items():
        plan={**config["world_base"],**override}
        n=invited if plan["number_invited"] is None else plan["number_invited"]
        entries,reach=funnel(config,plan,n,trial)
        details.extend({"scenario":name,**entry} for entry in entries)
        record=adjudicate(config,name,plan,reach,entries)
        all_cases.append(record)
        scored[name]=record
        by_path[name]=entries
        divisions.extend(regional(config,name,plan["divisions"],reach["unique_qualifying_households"]))
    plans=config["finance"]["plans"]
    high=plans["depicted_high"]
    plans={**plans,"high_robotics_delay":{**high,"robot_year":2044},
           "high_robotics_and_staffing_stress":{**high,"robot_year":2044,"world":"high_staffing_pressure"},
           "high_payer_pressure":{**high,"price_episode":25.5,"availability_fee":3.5,"field_premium":1.2},
           "high_fleet_owned_per_contact":{**high,"kit_capacity_contacts_per_year":1.0},
           "central_clinician_shared":{**plans["central_clinician"],"fixed":23500000,"kit_capacity_contacts_per_year":8.9,
                                       "availability_fee":10.0,"price_episode":69,"kit_discount":.58}}
    annual,summary=[],[]
    for case,plan in plans.items():
        rows=list(program_cash(config,case,plan,scored[plan["world"]],by_path[plan["world"]]))
        annual.extend(rows)
        point=next(r for r in rows if r["year"]==2036)
        summary.append({**point,"last_operating_year":rows[-1]["year"],"ten_year_npv":rows[-1]["cash_npv"],
                        "ten_year_peak_need":rows[-1]["peak_cash_need"]})
    services, service_summary = vendor_cash(config["finance"]["vendor"])
    for name,rows in {"clinical":trial,"encounter_fixtures":list(encounter_receipts()),"path_cost":details,"worlds":all_cases,
                      "household_divisions":divisions,"cash_annual":annual,"cash_summary":summary,
                      "service_annual":services,"service_summary":service_summary}.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in all_cases:
        print(row["scenario"],row["unique_qualifying_households"],row["cost_per_start"],row["strict_machine"],row["clinician_60"])


if __name__=="__main__":
    main()
