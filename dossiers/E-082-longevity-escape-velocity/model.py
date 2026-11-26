#!/usr/bin/env python3
"""Run cohort evidence tests and conditional long-horizon delivery plans."""

import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows
from trajectory import backsolve,base_survivors,compute,cost_reserve,inherited,reference,solve_endpoints


def public(config, evidence):
    payer=config["payer"]
    annual,summary=[],[]
    dates=config["comparison_ages"]
    for name,plan in inherited(payer["paths"]).items():
        rows=[]
        prototype={r["age"]:r["effective_coverage"] for r in evidence if r["case"]==plan["scenario"] and r["group"]=="fixed_us_proxy"}
        reached=prototype.get(dates[-1],0)
        for i in range(payer["years"]):
            year=payer["start_year"]+i
            age=year-config["birth_cohort"]
            last_coverage=min(1,reached*(1+.021*max(0,age-60)))
            assumed_coverage=prototype.get(age,last_coverage if age>dates[-1] else 0)
            population=base_survivors(config,age)
            sponsored=round(population*assumed_coverage*plan["payer_fraction_of_effective_coverage"])
            appointments=round(sponsored*plan["encounters"])
            supplies=sponsored*plan["annual_clinical_supply"]
            clinic=appointments*plan["visit_cost"]
            relative_field=plan["support_robot"] if year>=plan["robot_year"] else plan["support_staff"]
            support=sponsored*relative_field
            fixed=round(plan["governance"]*1.021**i)
            commission=round(plan["commissioning"]*((.36,.35,.29)[i] if i<3 else 0))
            cost=round((supplies+clinic+support+fixed)*(1+payer["management_reserve"])+commission)
            progress=sponsored/max(1,base_survivors(config,60)*reached*plan["payer_fraction_of_effective_coverage"]) if reached else min(1,.70+.06*i)
            progression=1 if age==60 else progress
            ceiling=round(plan["funding2036"]*(.04+.96*progression))
            rows.append({"plan":name,"year":year,"fixed_cohort_age":age,"surviving_planning_members":population,
                         "effective_total_coverage_assumed":round(assumed_coverage,6),"public_care_recipients":sponsored,
                         "appointments":appointments,"clinical_supply":supplies,"care_encounters":clinic,
                         "physical_fulfillment":support,"fixed_admin":fixed,"commissioning":commission,
                         "budget_needed":cost,"indicative_funding":ceiling,"gap":cost-ceiling})
        annual.extend(rows)
        point=next(r for r in rows if r["year"]==2036)
        summary.append({**point,"ten_year_cost":sum(r["budget_needed"] for r in rows),"ten_year_gap":sum(r["gap"] for r in rows),
                        "ten_year_present_cost":round(sum(r["budget_needed"]/(1+payer["discount"])**i for i,r in enumerate(rows,1)))})
    return annual,summary


def vendor(config):
    term,offer=config["term"],config["offer"]
    score_index=2036-term["first_year"]+1
    annual,summary=[],[]
    for name,case in config["cases"].items():
        us,other=plan_account_sales(offer,case,score_index,active_target=config["high_target"] if name=="depicted_high" else None,
                                    robotics_delay=name=="robotics_delay")
        projection=list(simulate(term,offer,case,us,other))
        annual.extend({"case":name,**r} for r in projection)
        point,end=projection[score_index-1],projection[-1]
        summary.append({"case":name,**point,"ten_year_npv":end["npv_including_year_zero"],
                        "ten_year_peak_cash_deficit":end["peak_cash_deficit"]})
    return annual,summary


def main():
    cfg=json.loads((HERE/"assumptions.json").read_text())
    ages=cfg["comparison_ages"]
    spec=inherited(cfg["scenarios"])
    high=spec["depicted_high"]
    high_rates=backsolve(ages,high["coverage"],high["target_gain_per_year"],high["floor"])
    gates,forecast=[],[]
    for name,case in spec.items():
        cuts=case.get("reductions",high_rates)
        if name=="plateau_only":
            cuts=backsolve(ages,case["coverage"],case["target_gain_per_year"],case["floor"])
        result,rows=compute(name,case,cfg,cuts)
        gates.append(result)
        forecast.extend(rows)
        if "group_coverage" in case:
            stratum_cuts=backsolve(ages,case["group_coverage"],case["group_target_gain_per_year"],case["floor"])
            stratum,subset_rows=compute(name,case,cfg,stratum_cuts,group=True)
            gates.append(stratum)
            forecast.extend(subset_rows)
    programs,program_summary=public(cfg,forecast)
    private,private_summary=vendor(cfg["vendor"])
    for label,data in {
        "cohort_reference":list(reference()),"threshold_magnitudes":list(solve_endpoints()),"dated_forecasts":forecast,"adjudications":gates,
        "lifetime_financing_sensitivity":list(cost_reserve(cfg,high["coverage"][-1],high_rates[-1])),
        "public_annual":programs,"public_summary":program_summary,"vendor_annual":private,"vendor_summary":private_summary
    }.items():
        write_rows(HERE/"projections"/f"{label}.csv",data)
    for r in gates:
        print(r["case"],r["group"],r["strict_plus_three_gate"],r["remaining_years_change"],r["conservative_lower_80"])


if __name__=="__main__":
    main()
