"""Regenerate E-027 physical workload, qualification and adoption ledgers."""

import csv
import json
from collections import defaultdict
from math import floor
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

from benchmark import replay

INPUT=json.loads((HERE/"assumptions.json").read_text())
TARGET=INPUT["target_year"]
GUARDED="guarded_robot_venue"
SCRIMMAGE="approved_scrimmage"


def upstream(dossier,name):
    with (HERE.parent/dossier/"projections"/(name+".csv")).open(newline="") as stream:
        yield from csv.DictReader(stream)


def physical():
    for release,make in ((.70,.60),(.92,.50),(.85,.58),(.60,.80),(.96,.58)):
        yield {"kind":"possession_chain","release_fraction":release,"conditional_make_fraction":make,
               "practical_make_fraction":round(release*make,6),"conditional_make_needed_to_match_reference_46_percent":round(.46/release,6)}


def timing():
    for distance in (1.75,3.0):
        for speed in (.8,1.2,1.6):
            for reception in (.50,.80,1.10):
                gap=.90
                yield {"initial_separation_m":distance,"mean_direct_close_speed_m_s":speed,"illustrative_boundary_m":gap,
                       "constant_speed_time_to_boundary_s":round((distance-gap)/speed,3),
                       "elapsed_cue_to_secured_receipt_s":reception,"remaining_in_two_second_window_s":round(2-reception,3),
                       "remaining_with_0_22_s_local_stabilization":round(2-reception-.22,3)}


def funding():
    for stage,resource,cost in (
        ("core","48 audited court days or separate scheduled blocks at two sites",48*2450),
        ("core","two independent evidence officials per block",48*2*485),
        ("core","four active defender appointments per block",48*4*155),
        ("core","24 trained athlete four-condition participation grants",24*4*550),
        ("core","ball feed, onboard trial technicians and support",27800),
        ("core","ethics, secure adjudication, accounting and publication",35400),
        ("core","access accommodations, insurance, spares and travel",49800),
        ("elite addendum","new elite cohort and 12 added audited sessions",102600),
        ("new venue addendum","third approved venue and 12 added independent sessions",94400),
    ):
        yield {"budget_scope":stage,"resource":resource,"usd_real_2026":cost}


def buyer_costs():
    for offer,hours,slots,fee in (
        ("moving_reception_training",None,320,9200),
        ("trained_human_sessions",.75,108,14600),
        ("guarded_robot_venue",None,125,49300),
        ("approved_scrimmage",None,95,64200),
        ("approved_scrimmage_with_required_guarded_and_e025",None,95,64200+49300+58000),
    ):
        yield {"offer":offer,"annual_paid_or_scheduled_sessions":slots,"annual_service_fee":fee,
               "buyer_fee_per_scheduled_session":round(fee/slots,2),
               "incumbent_loaded_human_roster_cost_at_two_42usd_hour_roles":round(hours*2*42*slots,2) if hours else ""}


def caps_and_accounts(offer,term,case,label,new,release,upstream_schedule):
    accepted=[[],[]]
    live=[0,0]
    diagnostics=[]
    for i,wanted in enumerate(zip(*new)):
        year=term["first_year"]+i
        commissioned=release is not None and year>=release
        auto=year>=case["verified_physical_automation"]
        capacity=offer["robot_limit"] if auto else offer["pre_robot_limit"]
        caps=(offer["us_sam"],offer["export_sam"]) if commissioned else (0,0)
        parent_year=None
        platform_us=platform_other=0
        if upstream_schedule:
            parent_year=min(year,max(upstream_schedule))
            platform_us,platform_other=upstream_schedule.get(parent_year,(0,0))
            caps=(min(caps[0],floor(platform_us*offer["parent_us_share"][label])),
                  min(caps[1],floor(platform_other*offer["parent_export_share"][label])))
        left=capacity if commissioned else 0
        for g,demand in enumerate(wanted):
            surviving=round(live[g]*(1-case["churn"]))
            if surviving>caps[g]:
                raise ValueError("A shrinking matched fleet requires explicit cancellations.")
            amount=min(left,demand,caps[g]-surviving)
            live[g]=surviving+amount
            accepted[g].append(amount)
            left-=amount
        diagnostics.append({"year":year,"physical_service_qualified":commissioned,"physical_automation_verified":auto,
                            "parent_projection_year":parent_year,"parent_us_active":platform_us,"parent_non_us_active":platform_other,
                            "max_us_active":caps[0],"max_non_us_active":caps[1],"new_global_install_limit":capacity if commissioned else 0,
                            "us_new_requested":wanted[0],"non_us_new_requested":wanted[1],"us_new_accepted":accepted[0][-1],
                            "non_us_new_accepted":accepted[1][-1]})
    return accepted,diagnostics


def cashflow(offer,term,case,accepted,commission,release):
    expense=offer if release is not None else {**offer,"initial_investment":0,"first_year_fixed_opex":0}
    rows=simulate(term,expense,case,*accepted)
    cash=npv=-expense["initial_investment"]*case["cost_multiplier"]
    peak=-cash
    for i,(r,cap) in enumerate(zip(rows,commission),1):
        saving=0
        if cap["physical_automation_verified"]:
            new=r["new_us_accounts"]+r["new_non_us_accounts"]
            saving=case["cost_multiplier"]*(new*offer["acquisition_and_onboarding_cost"]*offer["save_install_fraction"]
                       +r["account_years"]*offer["annual_account_cost"]*offer["save_service_fraction"])
        staged=(1-term["prelaunch_opex_fraction"])*r["fixed_cash_opex"] if not cap["physical_service_qualified"] else 0
        net=r["cash_flow_before_tax_debt"]+staged+saving
        cash+=net
        npv+=net/(1+term["discount_rate"])**i
        peak=max(-cash,peak)
        yield {**r,"year_since_commissioning":r["calendar_year"]-release+1 if cap["physical_service_qualified"] else "",
               "variable_cash_cost":round(r["variable_cash_cost"]-saving),"fixed_cash_opex":round(r["fixed_cash_opex"]-staged),
               "cash_flow_before_tax_debt":round(net),"cumulative_cash_including_year_zero":round(cash),"peak_cash_deficit":round(peak),
               "npv_including_year_zero":round(npv),"verified_automation_saving":round(saving)}


def projections():
    e025=defaultdict(dict)
    for row in upstream("E-025-humanoid-jump-shot","annual"):
        if row["offer"]=="sport_biped":
            e025[row["case"]][int(row["calendar_year"])]=(int(row["us_active_end"]),int(row["non_us_active_end"]))
    annual,admissions,summary,markets=[],[],[],[]
    guarded={}
    for name,offer in INPUT["offers"].items():
        markets.append({"offer":name,"buyer_unit":offer["unit"],"us_broad_tam":offer["us_tam"],"us_long_run_sam":offer["us_sam"],
                       "export_sam":offer["export_sam"],"central_us_annual_fee":offer["annual_us_fee"],
                       "mechanical_us_sam_value":offer["us_sam"]*offer["annual_us_fee"],"central_annual_service":offer["annual_account_cost"],
                       "central_one_time_account_commissioning":offer["acquisition_and_onboarding_cost"]})
        for label,case in INPUT["cases"].items():
            base=offer["start"]
            released=offer["release"][label]
            length=INPUT["term"]["operating_years"]+(released-base if released is not None else 0)
            term={**INPUT["term"],"first_year":base,"operating_years":length}
            weights=offer["central_us_new"].copy()
            while len(weights)<length:
                weights.append(round(weights[-1]*(1+term["tail_sales_growth"])))
            if label=="high":
                weights=[n if base+i>=released else 0 for i,n in enumerate(weights)]
            sales=plan_account_sales({**offer,"central_us_new":weights},case,TARGET-base+1,
                                     active_target=offer["high_target"] if label=="high" else None,robotics_delay=label=="robotics_delay")
            parent=e025[case["parent"]] if name==GUARDED else guarded[label] if name==SCRIMMAGE else None
            accepted,caps=caps_and_accounts(offer,term,case,label,sales,released,parent)
            result=list(cashflow(offer,term,case,accepted,caps,released))
            if name==GUARDED:
                guarded[label]={r["calendar_year"]:(r["us_active_end"],r["non_us_active_end"]) for r in result}
            annual.extend({"offer":name,"case":label,**r} for r in result)
            admissions.extend({"offer":name,"case":label,**r} for r in caps)
            now=result[TARGET-base]
            last=result[-1]
            summary.append({"offer":name,"case":label,"qualified_launch":released,"us_2036":now["us_active_end"],"non_us_2036":now["non_us_active_end"],
                            "new_us_2036":now["new_us_accounts"],"global_2036_receipts":now["revenue_us"]+now["revenue_non_us"],
                            "global_2036_cost_before_working_capital":sum(now[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex")),
                            "before_tax_cash_2036":now["cash_flow_before_tax_debt"],
                            "initial_cash_if_commit":0 if released is None else round(offer["initial_investment"]*case["cost_multiplier"]),
                            "peak_cash_need":last["peak_cash_deficit"],"ten_operating_year_npv_with_prep":last["npv_including_year_zero"],
                            "first_positive_cumulative_cash":next((r["calendar_year"] for r in result if r["cumulative_cash_including_year_zero"]>0),""),
                            "high_case_target":offer["high_target"] if label=="high" else ""})
    return {"annual":annual,"admissions":admissions,"summary":summary,"markets":markets}


def source_worlds():
    for milestone,central,low,high in (
        ("e025_recreational_and_trained",53.55,19.28,80.90),("moving_open",39.65,9.94,71.25),("live_noncontact_guard",20.99,3.31,51.51),
        ("guarded_two_seconds",13.70,2.01,35.98),("guarded_and_scrimmage",8.52,.75,31.85),("elite_same_unit",3.54,.32,13.45),
        ("matched_human_fallback_ordered",75.06,47.52,86.05),("guarded_given_si_by_2030",43.91,8.57,78.88),
        ("guarded_without_si_by_2030",16.47,2.86,37.42),("robot_share_in_ordered_comparison",21.86,3.70,52.01),
        ("central_elite_under_unknown_overlap",3.54,.64,7.61)
    ):
        yield {"event":milestone,"central_percent":central,"reported_low_percent":low,"reported_high_percent":high}


def main():
    p="E-025-humanoid-jump-shot"
    parent={r["case"]:r for r in upstream(p,"protocol_gates")}
    camera=next(r for r in upstream("E-026-networked-camera-jump-shots","qualification") if r["case"]=="all_gates")
    tables=replay(parent,list(upstream(p,"human_distribution")),list(upstream(p,"originals")),camera)
    tables.update(projections(),possession_sensitivity=list(physical()),timing_sensitivity=list(timing()),
                  independent_trial_budget=list(funding()),buyer_costs=list(buyer_costs()),worlds=list(source_worlds()))
    for name,rows in tables.items():
        write_rows(OUT/(name+".csv"),rows)


if __name__=="__main__":
    main()
