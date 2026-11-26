#!/usr/bin/env python3
"""Score wearable access defaults at the person level and replay program cash."""

import json
from pathlib import Path
import sys

from audit import evaluate_stacks
from population import qualify_records, score_worlds

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows


def product_cash(settings, name, plan, high_year_target):
    first_year=settings["first_year"]
    launch=plan["launch"]
    cash, npv, peak, wc=0,0,0,0
    previous_us,previous_export=0,0
    for year in range(first_year,launch+settings["periods"]):
        operating=year-launch
        reach=min(plan["us_tam"],round(plan["us_sam"]*1.085**max(0,year-2036)))
        target=high_year_target if year==2036 else plan["active_path"][operating] if operating>=0 else 0
        covered=min(reach,round(target*plan.get("demand",1)))
        covered_ext=min(plan["export_sam"],round(covered*plan["exports_rate"])) if year>=plan["first_exports"] else 0
        new=max(0,covered-round(previous_us*.90))+max(0,covered_ext-round(previous_export*.88))
        active_bills_us=(previous_us+covered)/2
        active_bills_export=(previous_export+covered_ext)/2
        price=plan["price"]*plan.get("price_factor",1)
        revenues_us=round(active_bills_us*price)
        revenues_ext=round(active_bills_export*price*settings["export_price_fraction"])
        revenue=revenues_us+revenues_ext
        robotic=year>=plan["automation_year"]
        physical_saving=.24*plan["physical_share"] if robotic else 0
        patient_cost=round((active_bills_us+active_bills_export)*plan["cost"]*(1-physical_saving))
        enrollment=round(new*plan["onboarding"])
        planned_integrations=round(plan["integration_count"]*(.32+min(operating,6)*.12)) if operating>=0 else 0
        connectors=planned_integrations*plan["integration_cost"]
        fixed=round(plan["first_fixed"]*1.047**operating) if operating>=0 else 0
        initial=plan["initial"] if year==first_year else 0
        capex=round(plan["floor_capital"]*(1+.11*max(0,operating))) if operating>=0 else 0
        next_wc=round(settings["working_capital"]*revenue)
        net=revenue-patient_cost-enrollment-connectors-fixed-initial-capex-(next_wc-wc)
        cash+=net
        npv+=net/(1+settings["discount"])**(year-first_year+1)
        peak=max(peak,-cash)
        wc=next_wc
        previous_us,previous_export=covered,covered_ext
        yield {"case":name,"year":year,"operating_year":max(0,operating+1),"us_active_covered_year_end":covered,
               "us_current_reachable":reach,"export_active_covered_year_end":covered_ext,"newly_onboarded_patients":new,
               "us_billable_patient_years":active_bills_us,"export_billable_patient_years":active_bills_export,
               "integrations":planned_integrations,"credential_fulfillment_automation":robotic,
               "us_revenue":revenues_us,"export_revenue":revenues_ext,"total_revenue":revenue,"support_and_issuance":patient_cost,
               "onboarding":enrollment,"interface_cost":connectors,"fixed_operations":fixed,"initial_build":initial,"capex":capex,
               "working_capital":wc,"net_annual_cash":net,"cash_since_start":cash,
               "discounted_cash":round(npv),"peak_deficit":peak}


def independent_service(settings):
    term=settings["term"]
    offer=settings["offer"]
    index=2036-term["first_year"]+1
    annual,summary=[],[]
    for label,premise in settings["cases"].items():
        us,export=plan_account_sales(offer,premise,index,robotics_delay=label=="robotics_delay")
        rows=list(simulate(term,offer,premise,us,export))
        annual.extend({"case":label,**r} for r in rows)
        summary.append({"case":label,**rows[index-1],"ten_year_cash_npv":rows[-1]["npv_including_year_zero"],
                        "ten_year_peak_deficit":rows[-1]["peak_cash_deficit"]})
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    checks, decisions=evaluate_stacks(config)
    status={result["stack"]:result for result in decisions}
    cohorts,divisions,gates=score_worlds(config,status)
    results={(r["scenario"],r["path"]):r for r in gates}
    figures={
        "local_base":round(results["local_only_leads","local"]["definite_protected_patients"]*.096),
        "central_managed":round(results["central","managed"]["definite_protected_patients"]*.39),
        "strict_central":round(results["central","strict"]["definite_protected_patients"]*.92),
        "depicted_high":results["depicted_high","strict"]["definite_protected_patients"],
    }
    plans=config["finance"]["plans"]
    high=plans["depicted_high"]
    managed=plans["central_managed"]
    plans={**plans,"high_robotics_delayed":{**high,"automation_year":2042},
           "high_procurement_demand_stress":{**high,"price_factor":.81,"demand":.63},
           "high_multiple_stack_stress":{**high,"integration_count":19,"integration_cost":199000,"cost":6.7},
           "central_shared_provider":{**managed,"price":12.7,"first_fixed":1810000,"integration_cost":69000},
           "high_cofunded_integrations":{**high,"price":18.1,"first_fixed":2500000,"integration_cost":120000}}
    figures.update(central_shared_provider=figures["central_managed"])
    annual,summary=[],[]
    for case,plan in plans.items():
        ledger=list(product_cash(config["finance"],case,plan,figures.get(case,figures["depicted_high"])))
        annual.extend(ledger)
        reference=next(r for r in ledger if r["year"]==2036)
        summary.append({**reference,"last_year":ledger[-1]["year"],"ten_operating_year_discounted_cash":ledger[-1]["discounted_cash"],
                        "peak_need":ledger[-1]["peak_deficit"]})
    verif,verif_summary=independent_service(config["finance"]["vendor"])
    frame=[config["people"]["outside_audited_frame"]|{
        "definite_eligible_person_years":config["people"]["total_definite_eligible"],
        "additional_potential_eligible":config["people"]["unlinked_possible_eligible"],
    }]
    for kind,rows in {"audit_receipts":checks,"stack_gates":decisions,"person_groups":cohorts,"census_divisions":divisions,
                      "market_gates":gates,"person_qualification":list(qualify_records(config,status)),"market_frame":frame,
                      "cash_annual":annual,"cash_summary":summary,"service_annual":verif,"service_summary":verif_summary}.items():
        write_rows(HERE/"projections"/f"{kind}.csv",rows)
    for result in gates:
        if result["path"]=="strict":
            print(result["scenario"],result["definite_protected_patients"],result["ten_pct"],result["highest_supported_path"])


if __name__=="__main__":
    main()
