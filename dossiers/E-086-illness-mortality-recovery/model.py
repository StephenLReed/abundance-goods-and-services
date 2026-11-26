#!/usr/bin/env python3
"""Replay national outcomes alongside conditional care and monitoring costs."""

import json
from pathlib import Path
import sys

from national_outcomes import high_coverage,injuries,national

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
sys.path.insert(0,str(HERE.parent/"E-079-aging-maintenance"))
from contract_model import plan_account_sales,simulate,write_rows
from evidence_model import inherit


def public(config,evidence):
    s=config["payer"]
    annual,summary=[],[]
    for name,plan in inherit(s["plans"]).items():
        info=evidence.get(plan["scenario"],{})
        rows=[]
        for i in range(s["years"]):
            year=s["first_year"]+i
            ramp=(.10,.23,.41,.62,.81,1,1.035,1.073,1.11,1.14)[i]
            prevention=round(config["at_risk_prevention_opportunities"]*info.get("effective_cause_coverage",0)*ramp)
            home=round(info.get("projected_actual_crude_acute_episodes",0)*info.get("planned_home_fraction_of_acute",0)*plan["home_scale"]*ramp)
            rehab=round(config["eligible_recovery_episodes"]*plan["rehab_use"]*ramp) if info else 0
            automated=year>=plan["robot_year"]
            p_cost=prevention*plan["prevention_unit"]
            h_cost=home*plan["home_unit"]
            r_cost=rehab*plan["rehab_unit"]
            ancillary=round(prevention*(11 if automated else 15)+home*(183 if automated else 264)+rehab*(42 if automated else 73))
            setup=round(plan["startup"]*((.30,.32,.23,.15)[i] if i<4 else 0))
            authority=round(plan["funds2036"]*(.18+.82*ramp))
            stewardship=round(plan["fixed"]*1.026**i)
            need=round((p_cost+h_cost+r_cost+ancillary+stewardship)*(1+s["reserve"])+setup)
            rows.append({"plan":name,"year":year,"prevention_supported_people":prevention,"qualifying_home_acute_care_episodes":home,
                         "rehabilitation_episode_starts":rehab,"prevention_services":p_cost,"hospital_level_home_delivery":h_cost,
                         "injury_therapy_and_navigation":r_cost,"segregated_field_ops":ancillary,"administrative_oversight":stewardship,
                         "commissioning":setup,"payer_requirement":need,"indicative_funding":authority,"gap":need-authority,
                         "home_acute_daily_census_equivalents":round(home*4.5/365/.81)})
        annual.extend(rows)
        date=next(r for r in rows if r["year"]==2036)
        summary.append({**date,"ten_year_requirement":sum(r["payer_requirement"] for r in rows),
                        "ten_year_present_cost":round(sum(r["payer_requirement"]/(1+s["discount"])**i for i,r in enumerate(rows,1)))})
    return annual,summary


def private(settings):
    term,offer=settings["term"],settings["offer"]
    at=2036-term["first_year"]+1
    all_years,summary=[],[]
    for name,plan in settings["cases"].items():
        dom,ext=plan_account_sales(offer,plan,at,active_target=settings["high_target"] if name=="depicted_high" else None,
                                   robotics_delay=name=="robotics_delay")
        years=list(simulate(term,offer,plan,dom,ext))
        all_years.extend({"case":name,**r} for r in years)
        point,end=years[at-1],years[-1]
        summary.append({"case":name,**point,"ten_year_npv":end["npv_including_year_zero"],
                        "ten_year_peak_deficit":end["peak_cash_deficit"]})
    return all_years,summary


def main():
    settings=json.loads((HERE/"assumptions.json").read_text())
    cases=inherit(settings["scenarios"])
    high=high_coverage(cases["depicted_high"],settings)
    results,age_breakdown,recovery,recovery_regions=[],[],[],[]
    for name,original in cases.items():
        plan={**original}
        if "mortality_target" in plan and plan["effect_coverage"]==1:
            plan["effect_coverage"]=high
        outcome,detail=national(name,plan,settings)
        rehab,injury_classes,regional=injuries(name,plan,settings)
        a=[outcome["mortality_gate"],outcome["illness_gate"],rehab["recovery_gate"]]
        gate="below" if "below" in a else "unresolved" if "unresolved" in a else "passes"
        moderate=all(q=="below" for q in a) and outcome["mortality_upper"]<=.80*settings["mortality_2023_2024"]
        results.append({**outcome,**rehab,"strict_outcomes_passed":a.count("passes"),"conjunction":gate,
                        "only_moderate_mortality_alternative":moderate})
        age_breakdown.extend(detail)
        recovery.extend(injury_classes)
        recovery_regions.extend(regional)
    annual,public_summary=public(settings,{r["case"]:r for r in results})
    business,commercial=private(settings["vendor"])
    for filename,rows in {"national_gates":results,"age_setting_account":age_breakdown,"injury_evidence":recovery,
                          "injury_region_coverage":recovery_regions,
                          "public_annual":annual,"public_summary":public_summary,
                          "vendor_annual":business,"vendor_summary":commercial}.items():
        write_rows(HERE/"projections"/f"{filename}.csv",rows)
    for out in results:
        print(out["case"],out["mortality_gate"],out["illness_gate"],out["recovery_gate"],out["conjunction"])


if __name__=="__main__":
    main()
