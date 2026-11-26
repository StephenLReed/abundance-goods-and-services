#!/usr/bin/env python3
"""Rerun two clinical validation sites, workflow adoption and funded operations."""

import json
from pathlib import Path
import sys

from score_validation import evaluate
from workflow import inherit,score,solve_activation

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows


def payer(config,gates):
    params=config["payer"]
    annual,summary=[],[]
    ramp=(.11,.23,.40,.62,.81,1,1.045,1.085,1.12,1.15)
    for name,plan in inherit(params["plans"]).items():
        row=gates.get(plan["scenario"],{})
        effective=row.get("confirmed_clinically_qualified_visits",0)
        if plan.get("use_existing"):
            effective=row["incumbent_validated_risk_use"]
        rows=[]
        for i in range(params["years"]):
            yr=params["first_year"]+i
            commissioned=ramp[i] if plan.get("use_existing") or yr>=2035 else 0
            uses=round(effective*commissioned)
            hours=uses*plan["decision_minutes"]/60
            field=round(uses*plan["physical_fraction"])
            amount=uses*plan["per_report"]
            acts=round(hours*plan["clinical_hour_cost"])
            physical=field*(plan["manual_field"] if yr<plan["robot_year"] else plan["robot_field"])
            fixed=round(plan["fixed"]*1.022**i)
            investment=round(plan["commissioning"]*((.26,.34,.24,.16)[i] if i<4 else 0))
            need=round((amount+acts+physical+fixed)*(1+params["admin_contingency"])+investment)
            agreed=round(plan["funding2036"]*(.18+.82*ramp[i]) if commissioned or not effective else
                         plan["funding2036"]*(.04+.09*ramp[i]))
            rows.append({"plan":name,"year":yr,"decision_visits":uses,"clinician_hours":round(hours,3),"physical_support_visits":field,
                         "report_cost":amount,"clinician_cost":acts,"physical_cost":physical,"fixed":fixed,
                         "commissioning":investment,"cost":need,"indicative_available_funds":agreed,"gap":need-agreed})
        annual.extend(rows)
        point=next(r for r in rows if r["year"]==2036)
        summary.append({**point,"ten_year_cost":sum(r["cost"] for r in rows),
                        "ten_year_present_cost":round(sum(r["cost"]/(1+params["discount"])**i for i,r in enumerate(rows,1)))})
    return annual,summary


def validation_budget(plan):
    rows,summary=[],[]
    for name,(participants,fixed) in plan["plans"].items():
        annual=[]
        for i in range(plan["years"]):
            year=plan["first_year"]+i
            stage=round(fixed*(.11,.14,.14,.16,.17,.13,.06,.04,.03,.02)[i])
            intake=participants if year==2032 else 0
            surveillance=round(participants*.21*plan["study_pass_per_person"]*((.75,.65,.45)[i-5])) if 5<=i<=7 else 0
            total=stage+intake*plan["study_pass_per_person"]+surveillance
            annual.append({"plan":name,"year":year,"new_external_validation_participants":intake,
                           "registry_surveillance_and_events":surveillance,"staged_validation_infrastructure":stage,"cost":total})
        rows.extend(annual)
        summary.append({"plan":name,"enrolled_participants":participants,"ten_year_validation_cost":sum(r["cost"] for r in annual),
                        "ten_year_present_cost":round(sum(r["cost"]/(1+plan["discount"])**i for i,r in enumerate(annual,1)))})
    return rows,summary


def private(plan):
    term,offer=plan["term"],plan["offer"]
    anchor=2036-term["first_year"]+1
    annual,summary=[],[]
    for label,case in plan["cases"].items():
        us,export=plan_account_sales(offer,case,anchor,active_target=plan["high_target"] if label=="depicted_high" else None,
                                    robotics_delay=label=="robotics_delay")
        rows=list(simulate(term,offer,case,us,export))
        annual.extend({"case":label,**r} for r in rows)
        point,end=rows[anchor-1],rows[-1]
        summary.append({"case":label,**point,"ten_year_npv":end["npv_including_year_zero"],"ten_year_peak_deficit":end["peak_cash_deficit"]})
    return annual,summary


def main():
    cfg=json.loads((HERE/"assumptions.json").read_text())
    rollouts=inherit(cfg["rollouts"])
    validation,decisions,quality=[],[],{}
    for label,profile in inherit(cfg["clinical_profiles"]).items():
        quality[label],events,net_gain=evaluate(profile,cfg["clinical_cohorts"],cfg["thresholds"])
        validation.extend({"profile":label,**row} for row in events)
        decisions.extend({"profile":label,**row} for row in net_gain)
    high=solve_activation(rollouts["depicted_high"],cfg)
    gates,visit_detail=[],[]
    for case,(profile,rollout) in cfg["scenarios"].items():
        allocation=rollouts[rollout]
        installation=high if allocation.get("target_confirmed") else allocation["installed"]
        measured,regions=score(allocation,cfg,installation,quality[profile])
        gates.append({"case":case,"profile":profile,**measured})
        visit_detail.extend({"case":case,**r} for r in regions)
    public,public_summary=payer(cfg,{r["case"]:r for r in gates})
    research,trial_summary=validation_budget(cfg["validation_finance"])
    vendor,vendor_summary=private(cfg["vendor"])
    for file,rows in {"validation_summary":validation,"decision_curves":decisions,"national_visit_gates":gates,
                      "regional_visit_records":visit_detail,"payer_annual":public,"payer_summary":public_summary,
                      "validation_cash_annual":research,"validation_cash_summary":trial_summary,
                      "vendor_annual":vendor,"vendor_summary":vendor_summary}.items():
        write_rows(HERE/"projections"/f"{file}.csv",rows)
    for r in gates:
        print(r["case"],r["clinical_validation"],r["main_fifteen_percent_gate"],r["workflow_confirmed_fraction_if_validated"])


if __name__=="__main__":
    main()
