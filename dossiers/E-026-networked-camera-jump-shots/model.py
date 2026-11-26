"""Reproduce E-026 observation ages, matched performance controls and deployment cases."""

import csv
import json
from collections import defaultdict
from math import ceil, floor, sqrt
from pathlib import Path
from statistics import NormalDist
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
UPSTREAM=HERE.parent/"E-025-humanoid-jump-shot"/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

from benchmark import replay

INPUT=json.loads((HERE/"assumptions.json").read_text())
TARGET=INPUT["target_year"]
ATTACH="ordinary_robot_live_attach"


def upstream(name):
    with (UPSTREAM/(name+".csv")).open(newline="") as data:
        yield from csv.DictReader(data)


def parent_capacity():
    capacity=defaultdict(dict)
    for r in upstream("annual"):
        if r["offer"]=="sport_biped":
            capacity[r["case"]][int(r["calendar_year"])]=(int(r["us_active_end"]),int(r["non_us_active_end"]))
    return capacity


def admitted(term, offer, case, label, demand, scope, launch):
    schedule=scope[case["parent"]]
    active=[0,0]
    admissions=[[],[]]
    diagnostics=[]
    geography=("us","foreign")
    for t,wants in enumerate(zip(*demand)):
        year=term["first_year"]+t
        deployed=launch is not None and year>=launch
        automation=year>=case["robotics_verified"]
        max_install=(offer["max_global_new_robot"] if automation else offer["max_global_new_pre_robot"]) if deployed else 0
        eligible=[offer["us_sam"],offer["export_sam"]] if deployed else [0,0]
        parent_year=min(year,max(schedule))
        parent_us,parent_export=schedule.get(parent_year,(0,0))
        if "allowed_parent_us_share" in offer:
            eligible=[min(eligible[0],floor(parent_us*offer["allowed_parent_us_share"][label])),
                      min(eligible[1],floor(parent_export*offer["allowed_parent_export_share"][label]))]
        slots=max_install
        for i,needed in enumerate(wants):
            surviving=round(active[i]*(1-case["churn"]))
            if surviving>eligible[i]:
                raise ValueError("State for expiring coverage needs a separate cancellation policy.")
            take=min(needed,eligible[i]-surviving,slots)
            admissions[i].append(take)
            active[i]=surviving+take
            slots-=take
        diagnostics.append({"year":year,"released":deployed,"verified_robotics_for_installation_and_service":automation,
                            "e025_platform_commercial_case":case["parent"],"e025_source_year":parent_year,"e025_active_us_sites":parent_us,
                            "e025_active_non_us_sites":parent_export,"global_new_install_limit":max_install,
                            **{f"{g}_eligible_active":eligible[i] for i,g in enumerate(geography)},
                            **{f"{g}_requested_new":wants[i] for i,g in enumerate(geography)},
                            **{f"{g}_accepted_new":admissions[i][-1] for i,g in enumerate(geography)}})
    return admissions,diagnostics


def annual(offer, term, case, admissions, diagnostics, launch):
    model_offer=offer if launch is not None else {**offer,"initial_investment":0,"first_year_fixed_opex":0}
    baseline=simulate(term,model_offer,case,*admissions)
    cash=npv=-model_offer["initial_investment"]*case["cost_multiplier"]
    peak=-cash
    for i,(r,d) in enumerate(zip(baseline,diagnostics),1):
        automation=0
        if d["verified_robotics_for_installation_and_service"]:
            new=r["new_us_accounts"]+r["new_non_us_accounts"]
            automation=case["cost_multiplier"]*(offer["onboarding_saving"]*offer["acquisition_and_onboarding_cost"]*new
                       +offer["service_saving"]*offer["annual_account_cost"]*r["account_years"])
        staging=(1-term["prelaunch_fixed_cost_fraction"])*r["fixed_cash_opex"] if not d["released"] else 0
        net=r["cash_flow_before_tax_debt"]+automation+staging
        cash+=net
        npv+=net/(1+term["discount_rate"])**i
        peak=max(peak,-cash)
        yield {**r,"variable_cash_cost":round(r["variable_cash_cost"]-automation),"fixed_cash_opex":round(r["fixed_cash_opex"]-staging),
               "cash_flow_before_tax_debt":round(net),"cumulative_cash_including_year_zero":round(cash),
               "npv_including_year_zero":round(npv),"peak_cash_deficit":round(peak),"savings_from_physical_automation":round(automation),
               "year_of_open_service":r["calendar_year"]-launch+1 if d["released"] else ""}


def finance():
    cap=parent_capacity()
    work,summary,market,admission_rows=[],[],[],[]
    for name,offer in INPUT["offers"].items():
        market.append({"offer":name,"paid_unit":offer["unit"],"us_tam":offer["us_tam"],"us_sam":offer["us_sam"],"export_sam":offer["export_sam"],
                       "central_us_fee":offer["annual_us_fee"],"mechanical_us_sam_annual_us_fee":offer["us_sam"]*offer["annual_us_fee"],
                       "direct_annual_per_account":offer["annual_account_cost"],"cash_per_new_account":offer["acquisition_and_onboarding_cost"]})
        for label,case in INPUT["cases"].items():
            start=offer["first_year"]
            launch=offer["first_qualified_year"][label]
            years=INPUT["term"]["operating_years"]+(launch-start if launch is not None else 0)
            term={**INPUT["term"],"first_year":start,"operating_years":years}
            ramp=offer["central_us_new"].copy()
            while len(ramp)<years:
                ramp.append(round(ramp[-1]*(1+term["long_run_new_sales_growth"])))
            if label=="high":
                ramp=[n if start+i>=launch else 0 for i,n in enumerate(ramp)]
            plan=plan_account_sales({**offer,"central_us_new":ramp},case,TARGET-start+1,
                                    active_target=offer["high_target"] if label=="high" else None,
                                    robotics_delay=label=="robotics_delay")
            accounts,diag=admitted(term,offer,case,label,plan,cap,launch)
            rows=list(annual(offer,term,case,accounts,diag,launch))
            work.extend({"offer":name,"case":label,**r} for r in rows)
            admission_rows.extend({"offer":name,"case":label,**r} for r in diag)
            now=rows[TARGET-start]
            last=rows[-1]
            summary.append({"offer":name,"case":label,"released_year":launch,"us_active_2036":now["us_active_end"],
                            "non_us_active_2036":now["non_us_active_end"],"new_us_2036":now["new_us_accounts"],
                            "receipts_2036":now["revenue_us"]+now["revenue_non_us"],
                            "cost_before_working_capital_2036":sum(now[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex")),
                            "net_cash_2036":now["cash_flow_before_tax_debt"],"peak_cash_need":last["peak_cash_deficit"],
                            "startup_investment":0 if launch is None else round(offer["initial_investment"]*case["cost_multiplier"]),
                            "ten_operating_year_npv_including_prelaunch":last["npv_including_year_zero"],
                            "first_positive_cumulative_cash":next((r["calendar_year"] for r in rows if r["cumulative_cash_including_year_zero"]>0),""),
                            "canon_high_adoption_target":offer["high_target"] if label=="high" else ""})
    return {"annual":work,"summary":summary,"market":market,"admissions":admission_rows}


def physical_sizing():
    for kind,values in (("frame_rate_hz",(25,30,60,100,200)),("measured_estimator_age_ms",(15,35,75,120,250))):
        for item in values:
            interval=1000/item if kind=="frame_rate_hz" else item
            t=interval/1000
            yield {"kind":kind,"selected_value":item,"time_ms":round(interval,3),"travel_at_2_m_s_cm":round(200*t,3),
                   "travel_at_9_m_s_cm":round(900*t,3),"illustrative_prediction_error_bound_cm":
                   round(100*(.25*t+.5*4*t*t+2*.003),3) if kind=="measured_estimator_age_ms" else "",
                   "prediction_assumption":"0.25 m/s speed uncertainty, 4 m/s^2 residual acceleration, and 3 ms clock uncertainty"
                   if kind=="measured_estimator_age_ms" else ""}


def sizing_stats():
    for n in (480,960,1152,1920):
        for rho in (0,.025,.06):
            effective=n/(1+rho*47)
            z=NormalDist().inv_cdf(.95)
            lower=.05-z*sqrt((.5*.5+.55*.45)/effective)
            yield {"original_attempts_per_arm":n,"assumed_intrablock_correlation":rho,"examples_per_block":48,
                   "illustrative_effective_attempts_unpaired":round(effective,2),
                   "illustrative_single_95_lower_bound_pp":round(100*lower,4)}


def transport():
    for count,rate,length,days in ((6,8,60,1),(6,8,90,7),(2,4,90,7),(4,5,120,3)):
        active=count*rate
        gigabytes=active*length*60*days/8000
        yield {"feed_count":count,"mbit_per_second_each":rate,"daily_capture_minutes":length,"retention_days":days,
               "simultaneous_payload_mbit_per_second":active,"decimal_gb_before_overhead":round(gigabytes,3)}


def trial_funding():
    for item,cost in (
        ("24 sessions and operator court access",51600),("qualified on-device staff, field runner and spare parts",49300),
        ("original participant sessions, refresh and permissions",35400),("two independent audit camera tracks",38200),
        ("ordinary rights, existing calibration and isolated replay",26500),("dedicated rental, commissioning and teardown",28800),
        ("independent statistical audit and embargoed packet",33900),("travel, accessibility and insurance",18800),
    ):
        yield {"item":item,"constant_2026_dollars":cost}


def worlds():
    for event,central,low,high in (
        ("e025_audited",78.30,45.67,89.47),("ordinary_material",23.86,6.82,39.88),("ordinary_lower_five",12.16,2.57,27.07),
        ("ordinary_late_conjunction",8.11,1.67,18.52),("ordinary_holdout_conjunction",15.83,4.36,27.61),
        ("dedicated_material",40.33,15.99,59.89),("map_replay_material",27.72,10.90,41.70),
        ("ordinary_improves_already_trained_winner",14.49,2.61,30.93),("added_national_trained_rescue",2.50,1.00,2.50),
        ("national_trained_onboard_or_rescue",56.04,20.28,82.31),("ordered_dedicated",27.84,13.57,32.86),("ordered_map_replay",19.11,9.25,22.82),
    ):
        yield {"source_event":event,"central_percent":central,"scenario_low_percent":low,"scenario_high_percent":high}


def main():
    parent={r["case"]:r for r in upstream("protocol_gates")}
    tables=replay(parent,list(upstream("originals")),list(upstream("human_distribution")))
    tables.update(finance(),timing_sensitivity=list(physical_sizing()),sampling_sensitivity=list(sizing_stats()),
                  transport_budget=list(transport()),independent_trial_budget=list(trial_funding()),worlds=list(worlds()))
    for label,rows in tables.items():
        write_rows(OUT/(label+".csv"),rows)


if __name__=="__main__":
    main()
