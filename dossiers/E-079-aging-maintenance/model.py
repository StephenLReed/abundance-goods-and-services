#!/usr/bin/env python3
"""Replay independent biological, delivery, trial investment, and payer outcomes."""

import json
from pathlib import Path
import sys

from evidence_model import calendar, delivery, inherit, study

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def funding(config, cases, steady_state):
    params=config["payer"]
    rows, summary=[],[]
    for label,plan in inherit(params["plans"]).items():
        opening=cases[plan["scenario"]]
        begin=params["first_year"]
        variant=[]
        ramp=(.08,.20,.45,.73,1,1.055,1.115,1.17,1.22,1.27)
        for i in range(params["years"]):
            year=begin+i
            assumption=steady_state if year>2036 and plan.get("continue_steady_state") else opening
            proof_window=(plan.get("incumbent") or year>=2036)
            volume=(1 if plan.get("continue_steady_state") else ramp[i]) if proof_window else 0
            starts=round(assumption["course_starts"]*volume)
            completions=round(assumption["completed_courses"]*volume)
            visits=round(assumption["encounters"]*volume)
            site_progress=(.05,.19,.54,.88,1,1,1,1,1,1)[i]
            sites=round(assumption["operating_network_sites"]*site_progress)
            prior_progress=(0,.05,.19,.54,.88,1,1,1,1,1)[i]
            commissioning=round(assumption["operating_network_sites"]*(site_progress-prior_progress))*plan["site_capital"]
            supply=starts*plan["course_cost_at_start"]
            clinical=visits*plan["encounter_cost"]
            support=round(starts*(plan["field_manual"] if year<plan["robot_year"] else plan["field_robot"]))
            governance=round(plan["fixed_opex"]*(.41+.59*site_progress))
            total=round((supply+clinical+support+governance)*(1+params["cost_reserve"])+commissioning)
            agreed=round(plan["budget2036"]*(.10+.90*ramp[i]) if proof_window else
                         plan["budget2036"]*(.012+.035*site_progress))
            variant.append({"plan":label,"year":year,"commissioned_sites":sites,"starts":starts,
                            "completed_episodes":completions,"delivered_appointments":visits,"course_procurement":supply,
                            "approved_delivery_and_monitoring":clinical,"facility_and_distribution_opex":support,
                            "oversight_and_operations":governance,"commissioning_capital":commissioning,"payer_cost":total,
                            "indicative_funding":agreed,"gap":total-agreed})
        rows.extend(variant)
        point=next(r for r in variant if r["year"]==2036)
        summary.append({**point,"ten_year_cost":sum(r["payer_cost"] for r in variant),
                        "ten_year_gap":sum(r["gap"] for r in variant),"ten_year_present_cost":round(sum(
                            r["payer_cost"]/(1+params["discount"])**i for i,r in enumerate(variant,1)))})
    return rows,summary


def trial_investment(plan):
    all_rows,summary=[],[]
    for label, scale in plan["cases"].items():
        population=30600 if label.startswith("high") or label=="depicted_high" else 6200 if label=="base" else 14400
        rows=[]
        for index in range(plan["years"]):
            year=plan["first_year"]+index
            n=population if year==2030 else 0
            maintained=population if 2031<=year<=2035 else 0
            fixed_scale=(.15,.22,.32,.54,.48,.48,.48,.48,.81,1)[index]
            fixed=round(plan["dossier_and_quality"]*fixed_scale*scale)
            screening_cost=round(n*plan["enrollment_cost"]*(1.35 if label=="high_recruitment_cost" else 1))
            monitoring=round(maintained*plan["followup_annual_per_person"]*(1.17 if label=="high_recruitment_cost" else 1))
            rows.append({"case":label,"year":year,"trial_participants_enrolled":n,"annual_followup_slots":maintained,
                         "enrollment_operating_cost":screening_cost,"followup_operating_cost":monitoring,
                         "quality_and_development_cost":fixed,"total":fixed+screening_cost+monitoring})
        all_rows.extend(rows)
        summary.append({"case":label,"participants":population,"ten_year_research_cash":sum(r["total"] for r in rows),
                        "ten_year_present_cost":round(sum(r["total"]/(1+plan["discount"])**i for i,r in enumerate(rows,1)))})
    return all_rows,summary


def vendor(plan):
    term,offer=plan["term"],plan["offer"]
    scored=2036-term["first_year"]+1
    projection,summary=[],[]
    for case,assumption in plan["cases"].items():
        domestic,international=plan_account_sales(offer,assumption,scored,
            active_target=plan["high_target"] if case=="depicted_high" else None,robotics_delay=case=="robotics_delay")
        rows=list(simulate(term,offer,assumption,domestic,international))
        projection.extend({"case":case,**r} for r in rows)
        checkpoint,end=rows[scored-1],rows[-1]
        summary.append({"case":case,**checkpoint,"ten_year_npv":end["npv_including_year_zero"],
                        "ten_year_peak_deficit":end["peak_cash_deficit"]})
    return projection,summary


def main():
    settings=json.loads((HERE/"assumptions.json").read_text())
    trials,domains,events,calendars,scenarios,regions=[],[],[],[],[],[]
    clinical_programs=inherit(settings["clinical_profiles"])
    implementations=inherit(settings["delivery"])
    high_schedule=calendar(settings["timelines"]["fast"],settings["reference_month"])
    high_settings,_=delivery("depicted_high",implementations["national_brief"],settings,high_schedule)
    steady_state,_=delivery("high_touch_steady_state",{**implementations["monitored_chairs"],"months":12,"steady_state":True},
                            settings,{"months_for_completed_access_until_cutoff":12})
    for name,(profile,path,route) in settings["scenarios"].items():
        schedule=calendar(settings["timelines"][path],settings["reference_month"])
        clinical,partial,t,d,e=study(name,clinical_programs[profile],settings,schedule)
        route_details=implementations[route]
        if route_details.get("retain_high_site_throughput"):
            route_details={**route_details,"per_site_day":high_settings["start_slots_per_site_day"]}
        capacity,r=delivery(name,route_details,settings,schedule)
        trials.extend(t)
        domains.extend(d)
        events.extend(e)
        regions.extend(r)
        calendars.append({"case":name,"calendar":path,**schedule})
        if clinical=="passes" and capacity["joint_service_gate"]:
            outcome="near_halt_and_broad_no_cost"
        elif clinical=="passes":
            outcome="near_halt_without_qualified_access"
        elif clinical=="unresolved":
            outcome="clinical_unresolved"
        elif partial:
            outcome="partial_slows"
        else:
            outcome="no_qualifying_near_halt"
        scenarios.append({"case":name,"clinical_gate":clinical,"partial_evidence":partial,**capacity,"result":outcome})
    payer,payer_summary=funding(settings,{r["case"]:r for r in scenarios},steady_state)
    investment,research_summary=trial_investment(settings["r_and_d"])
    commercial,commercial_summary=vendor(settings["vendor"])
    for fname,rows in {"outcome_gates":scenarios,"clinical_trials":trials,"functional_domains":domains,
                       "event_classes":events,"candidate_calendar":calendars,"regional_service":regions,
                       "payer_annual":payer,"payer_summary":payer_summary,"research_cash":investment,"research_summary":research_summary,
                       "vendor_annual":commercial,"vendor_summary":commercial_summary}.items():
        write_rows(HERE/"projections"/f"{fname}.csv",rows)
    for result in scenarios:
        print(result["case"],result["result"],result["completed_courses"])


if __name__=="__main__":
    main()
