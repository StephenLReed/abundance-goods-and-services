#!/usr/bin/env python3
"""Run the clinical basket, verified stock, procurement and commercial scenarios."""

import json
from pathlib import Path
import sys

from portfolio_delivery import backsolve,clinical_status,course_path,summarize

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
sys.path.insert(0,str(HERE.parent/"E-079-aging-maintenance"))
from contract_model import plan_account_sales,simulate,write_rows
from evidence_model import inherit


def procurement(config, flow):
    settings=config["finance"]
    annual,summary,indications=[],[],[]
    for name,plan in inherit(settings["public_assumptions"]).items():
        rows=[]
        for i in range(settings["years"]):
            year=settings["first_year"]+i
            cases=[r for r in flow if r["case"]==plan["route"] and r["year"]==year]
            mode=plan["robot_year"]<=year
            medicine=services=monitoring=public=total=beds=0
            for r in cases:
                d=config["indications"][r["indication"]]
                completed=r["unique_new_completions"]
                released=round(completed*d["net_supply_price"]*plan["cost_scale"])
                service=round(completed*d["care_cost"]*(.95 if mode else 1)*plan["cost_scale"])
                follow=round(r["possible_retained_stock"]*d["followup"])
                all_cost=released+service+follow
                public_slice=round(all_cost*d["covered_public"])
                bed=completed*30/.70/365 if d["group"]=="blood" else 0
                beds+=bed
                medicine+=released
                services+=service
                monitoring+=follow
                public+=public_slice
                total+=all_cost
                indications.append({"plan":name,"year":year,"indication":r["indication"],"new_courses":completed,
                                    "net_product":released,"clinical_services":service,"registry_followup":follow,
                                    "aggregate_covered_invoice":all_cost,"public_routed_invoice":public_slice,
                                    "staffed_bed_equivalents_sensitivity":round(bed,4)})
            startup=round(plan["startup"]*((.31,.33,.24,.12)[i] if i<4 else 0))
            overhead=round(settings["fixed_overhead"]*(.45+.10*i))
            public_needed=public+round(.59*overhead)+startup
            allocation=(.24,.35,.53,.70,.84,1,1.05,1.10,1.16,1.22)[i]
            funds=round(plan["funds2036"]*allocation)
            rows.append({"plan":name,"year":year,"gross_distinct_new_courses":sum(r["unique_new_completions"] for r in cases),
                         "net_supply_spend":medicine,"clinical_services":services,"participant_followup":monitoring,
                         "full_payer_and_provider_invoice":total,"shared_overhead":overhead,"public_capex":startup,
                         "estimated_staffed_beds_blood":round(beds,3),"public_need":public_needed,"indicative_public_funds":funds,
                         "public_gap":public_needed-funds})
        annual.extend(rows)
        checkpoint=next(r for r in rows if r["year"]==2036)
        summary.append({**checkpoint,"ten_year_public_need":sum(r["public_need"] for r in rows),
                        "ten_year_public_present_cost":round(sum(r["public_need"]/(1+settings["discount"])**i
                                                                  for i,r in enumerate(rows,1)))})
    return annual,summary,indications


def market(config):
    for indication,d in config["indications"].items():
        rate=d["net_supply_price"]+d["care_cost"]
        sam=round(d["eligible"]*.25)
        yield {"indication":indication,"stock_based_us_eligible_tam":d["eligible"],"scoped_reachable_sam":sam,
               "net_invoice_per_course":rate,"one_time_stock_market":d["eligible"]*rate,"reachable_stock_market":sam*rate}


def vendor(config):
    term,offer=config["term"],config["offer"]
    fifth=2036-term["first_year"]+1
    annual,summary=[],[]
    for name,plan in config["cases"].items():
        us,international=plan_account_sales(offer,plan,fifth,active_target=config["high_target"] if name=="depicted_high" else None,
                                             robotics_delay=name=="robotics_delay")
        rows=list(simulate(term,offer,plan,us,international))
        annual.extend({"case":name,**r} for r in rows)
        point,end=rows[fifth-1],rows[-1]
        summary.append({"case":name,**point,"ten_year_npv":end["npv_including_year_zero"],
                        "ten_year_peak_deficit":end["peak_cash_deficit"]})
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    plans=inherit(config["scenarios"])
    scale_high=backsolve(plans["depicted_high"],config)
    flow,clinical,outcomes=[],[],[]
    for name,plan in plans.items():
        scale=scale_high if "target_penetration" in plan else plan["scale"]
        r=course_path(name,plan,config,scale)
        flow.extend(r)
        outcomes.append(summarize(name,plan,config,scale,r))
        for indication,profile in config["evidence_profiles"].items():
            source={**profile,**plan.get("overrides",{}).get(indication,{})}
            clinical.append({"case":name,"indication":indication,**clinical_status(source,config["cutoff"])})
    public,summary,sub=procurement(config,flow)
    private,ps=vendor(config["vendor"])
    for name,r in {"portfolio_gates":outcomes,"clinical_indications":clinical,"annual_treated_stock":flow,
                   "course_market":list(market(config)),"public_annual":public,"public_summary":summary,
                   "payer_indication_cost":sub,"vendor_annual":private,"vendor_summary":ps}.items():
        write_rows(HERE/"projections"/f"{name}.csv",r)
    for g in outcomes:
        print(g["case"],g["clinical_and_stock_four_indication_gate"],g["confirmed_indications_twenty_percent"],g["2036_total_unique_completions"])


if __name__=="__main__":
    main()
