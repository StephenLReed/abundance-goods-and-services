"""Reproduce original-frame evidence, distinct national scenarios and business economics."""

import json
from math import floor, prod
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

from benchmark import replay

INPUT=json.loads((HERE/"assumptions.json").read_text())
TARGET=INPUT["target_year"]
ATTACH="consented_continuity"
ATTACH_PARENTS=("local_home_assistant","authorized_work_assistant","public_service_connector")


def national():
    adoption,joined=[],[]
    for case,data in INPUT["public_coverage_scenarios"].items():
        for field in ("home","work","public"):
            reachable,repeat,success=data[field]
            share=prod(data[field])
            denom=data["employed_adults" if field=="work" else "adults"]
            adoption.append({"case":case,"domain":field,"adult_denominator":denom,"credible_channel_coverage":reachable,
                             "repeated_eligible_use_given_coverage":repeat,"observed_cadence_and_task_success_given_use":success,
                             "national_planning_share":round(share,7),"projected_people":round(denom*share)})
        rates=(data["employed_home"],prod(data["work"]),data["employed_public"])
        lo,hi=max(0,sum(rates)-2),min(rates)
        assumed=data["all_three_employed"]
        if not lo<=assumed<=hi:
            raise ValueError("Same-person usage must fit the original employed margins.")
        grant=data["grant_across_contexts"]
        outcome=data["useful_after_grant"]
        attained=assumed*grant*outcome
        joined.append({"case":case,"employed_denominator":data["employed_adults"],"work_home_public_joint_overlap":assumed,
                       "lowest_compatible_overlap":round(lo,7),"highest_compatible_overlap":round(hi,7),
                       "consented_handoff_given_joint_cadence":grant,"same_approved_field_useful_given_handoff":outcome,
                       "continuity_share":round(attained,7),"employed_people_with_verified_continuity":round(attained*data["employed_adults"])})
    return {"national_adoption":adoption,"national_continuity":joined}


def stress_work():
    # This fixes a hypothetical labor force and rates of use for arithmetic.
    # It is not an unemployment or market propagation forecast.
    data=INPUT["public_coverage_scenarios"]["central"]
    for u in (.05,.20,.50,.75):
        workers=round(174000000*(1-u))
        yield {"assumed_labor_force":174000000,"assumed_unemployment_rate":u,"employed_people":workers,
               "central_work_qualification_rate_held_fixed":round(prod(data["work"]),7),
               "work_service_people_at_fixed_rate":round(workers*prod(data["work"])),
               "strict_continuity_people_at_fixed_rate":round(workers*prod(data[k] for k in ("all_three_employed","grant_across_contexts","useful_after_grant")))}


def constrain(offer,term,case,label,pipeline,release,parent_options):
    admissions=[[],[]]
    active=[0,0]
    diagnostics=[]
    parent_limits="parent_home_and_work_fraction" in offer
    for t,wanted in enumerate(zip(*pipeline)):
        year=term["first_year"]+t
        ready=year>=release
        physical=year>=case["qualified_physical"]
        declared_ceiling=(offer["new_global_capacity_automated"] if physical else offer["new_global_capacity_manual"]) if ready else 0
        caps=(offer["us_sam"],offer["export_sam"]) if ready else (0,0)
        coverage={}
        if parent_limits:
            options={}
            for p in ATTACH_PARENTS:
                curve=parent_options[p,label]
                source_year=min(year,max(curve))
                options[p]=curve.get(source_year,(0,0))
                coverage[f"{p}_source_year"]=source_year
            fraction=offer["parent_home_and_work_fraction"][label]
            public_per_site=offer["public_effectively_reachable_workers_per_site"][label]
            caps=tuple(min(caps[i],floor(fraction*options[ATTACH_PARENTS[0]][i]),
                           floor(fraction*options[ATTACH_PARENTS[1]][i]),public_per_site*options[ATTACH_PARENTS[2]][i]) for i in range(2))
            for p,(us,foreign) in options.items():
                coverage[f"{p}_us_active"]=us
                coverage[f"{p}_export_active"]=foreign
        left=declared_ceiling
        for i,demand in enumerate(wanted):
            retained=round(active[i]*(1-case["churn"]))
            if retained>caps[i]:
                raise ValueError("A smaller authorization or audience ceiling requires explicit removal and contract adjustment.")
            accept=min(demand,caps[i]-retained,left)
            active[i]=retained+accept
            admissions[i].append(accept)
            left-=accept
        diagnostics.append({"year":year,"qualified_release":ready,"qualified_physical_automation":physical,"eligible_us_accounts":caps[0],
                            "eligible_export_accounts":caps[1],"new_global_service_capacity":declared_ceiling,
                            "new_us_requested":wanted[0],"new_export_requested":wanted[1],"new_us_accepted":admissions[0][-1],
                            "new_export_accepted":admissions[1][-1],**coverage})
    return admissions,diagnostics


def cashflow(offer,term,case,admissions,scope,launch):
    baseline=simulate(term,offer,case,*admissions)
    cash=npv=-offer["initial_investment"]*case["cost_multiplier"]
    peak=-cash
    for i,(r,d) in enumerate(zip(baseline,scope),1):
        ready=d["qualified_release"]
        delta=0
        if d["qualified_physical_automation"]:
            n=r["new_us_accounts"]+r["new_non_us_accounts"]
            delta=case["cost_multiplier"]*(offer["annual_account_cost"]*offer["service_saving"]*r["account_years"]
                  +offer["acquisition_and_onboarding_cost"]*offer["install_saving"]*n)
        staged=0 if ready else (1-term["prelaunch_fixed_fraction"])*r["fixed_cash_opex"]
        net=r["cash_flow_before_tax_debt"]+delta+staged
        cash+=net
        npv+=net/(1+term["discount_rate"])**i
        peak=max(-cash,peak)
        yield {**r,"year_of_qualified_service":r["calendar_year"]-launch+1 if ready else "",
               "variable_cash_cost":round(r["variable_cash_cost"]-delta),"fixed_cash_opex":round(r["fixed_cash_opex"]-staged),
               "cash_flow_before_tax_debt":round(net),"cumulative_cash_including_year_zero":round(cash),"peak_cash_deficit":round(peak),
               "npv_including_year_zero":round(npv),"physical_ops_saving":round(delta)}


def financial():
    annual,summary,capacity,markets,continuity=[],[],[],[],[]
    parents={}
    for name,offer in INPUT["offers"].items():
        markets.append({"offer":name,"unit":offer["unit"],"us_tam":offer["us_tam"],"us_sam":offer["us_sam"],"export_sam":offer["export_sam"],
                        "central_us_fee":offer["annual_us_fee"],"mechanical_annual_us_sam":offer["annual_us_fee"]*offer["us_sam"],
                        "acquisition_and_onboarding_cost":offer["acquisition_and_onboarding_cost"],"direct_annual_service":offer["annual_account_cost"]})
        for label,case in INPUT["cases"].items():
            start=offer["start"]
            launch=offer["release"][label]
            years=INPUT["term"]["operating_years"]+launch-start
            term={**INPUT["term"],"first_year":start,"operating_years":years}
            plan=offer["central_us_new"].copy()
            while len(plan)<years:
                plan.append(round(plan[-1]*(1+term["post_ramp_growth"])))
            if label=="high":
                plan=[n if start+i>=launch else 0 for i,n in enumerate(plan)]
            desired=plan_account_sales({**offer,"central_us_new":plan},case,TARGET-start+1,
                                        active_target=offer["high_target"] if label=="high" else None,
                                        robotics_delay=label=="robotics_delay")
            arrived,scope=constrain(offer,term,case,label,desired,launch,parents)
            rows=list(cashflow(offer,term,case,arrived,scope,launch))
            if name in ATTACH_PARENTS:
                parents[name,label]={r["calendar_year"]:(r["us_active_end"],r["non_us_active_end"]) for r in rows}
            annual.extend({"offer":name,"case":label,**r} for r in rows)
            if name==ATTACH:
                continuity.extend({"case":label,**d} for d in scope)
            keys=tuple(k for k in scope[0] if not any(p in k for p in ATTACH_PARENTS))
            capacity.extend({"offer":name,"case":label,**{k:d[k] for k in keys}} for d in scope)
            current=rows[TARGET-start]
            last=rows[-1]
            summary.append({"offer":name,"case":label,"release_year":launch,"active_us_2036":current["us_active_end"],
                            "active_export_2036":current["non_us_active_end"],"new_us_2036":current["new_us_accounts"],
                            "global_2036_receipts":current["revenue_us"]+current["revenue_non_us"],
                            "global_2036_operating_cash_cost_before_wc":sum(current[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex")),
                            "global_2036_cash":current["cash_flow_before_tax_debt"],"peak_cash_draw":last["peak_cash_deficit"],
                            "startup":round(offer["initial_investment"]*case["cost_multiplier"]),
                            "ten_year_operating_npv_with_prep":last["npv_including_year_zero"],
                            "first_positive_cumulative_cash":next((r["calendar_year"] for r in rows if r["cumulative_cash_including_year_zero"]>0),""),
                            "high_case_target":offer["high_target"] if label=="high" else ""})
    return {"annual":annual,"summary":summary,"capacity":capacity,"markets":markets,"continuity_capacity":continuity}


def engineering():
    for accounts,episodes,payload in ((1000000,6,1250),(10000000,12,2000),(24000000,16,2400)):
        days=365
        tokens_daily=accounts*episodes*payload/7
        yield {"paid_accounts":accounts,"useful_or_failed_attempted_episodes_per_week":episodes,"effective_tokens_per_attempt":payload,
               "daily_tokens":round(tokens_daily),"hypothetical_cost_at_1_real_dollar_per_million_per_year":round(tokens_daily*days/1000000),
               "hypothetical_cost_per_account_at_same_price":round(tokens_daily*days/(1000000*accounts),4)}


def task_sensitivity():
    for coverage,conditional_use in ((.75,.75),(.60,.75),(.90,.80)):
        yield {"metric":"coverage_times_verified_use","first_input":coverage,"second_input":conditional_use,"third_input":"",
               "computed_share":round(coverage*conditional_use,7)}
    for context,useful,follow_through in ((.94,.92,.96),(.88,.92,.90),(.99,.93,.97)):
        yield {"metric":"context_usefulness_and_confirmed_result","first_input":context,"second_input":useful,"third_input":follow_through,
               "computed_share":round(context*useful*follow_through,7)}
    for false_signal in (.01,.003):
        valid_signal=.03*.90
        yield {"metric":"precision_for_rare_optional_cue","first_input":.03,"second_input":.90,"third_input":false_signal,
               "computed_share":round(valid_signal/(valid_signal+(1-.03)*false_signal),7)}


def survey_budget():
    for line,units,price in (
        ("independent representative recruitment and accessible diaries",24000,205),
        ("original 8-week follow-through stipends",24000,145),
        ("independently corroborated adjudication, opt-in validation subset",7800,180),
        ("state and provider field agreements plus nonmetro audits",30,47500),
        ("statistical replicates, weights, independent publication and audit access",1,1050000),
        ("secure storage, local export controls, translation and accessibility",1,710000),
    ):
        yield {"resource":line,"units":units,"unit_cost_real_2026":price,"cost_real_2026":units*price}


def source_probabilities():
    for k,central,low,high in (
        ("home",77.64,48.00,93.99),("work",82.54,57.10,95.30),("public_at_30",66.12,36.10,88.14),
        ("joint_three",44.82,10.90,80.56),("joint_public_half",29.37,4.15,69.24),
        ("joint_and_continuity",25.41,2.76,64.37),("joint_high_intensity",32.32,4.55,72.50),
        ("ordered_prompted_alternative",49.53,18.44,67.19),("ambient_share_in_ordered_comparison",47.51,13.96,81.38),
        ("central_joint_fixed_margin_dependence",44.82,31.62,66.12)
    ):
        yield {"source_milestone":k,"central_percent":central,"lower_percent":low,"upper_percent":high}


def main():
    rows=replay()
    rows.update(national())
    rows.update(financial(),worker_denominator_stress=list(stress_work()),compute_example=list(engineering()),task_sensitivity=list(task_sensitivity()),
                survey_budget=list(survey_budget()),worlds=list(source_probabilities()))
    for name,ledger in rows.items():
        write_rows(OUT/(name+".csv"),ledger)


if __name__=="__main__":
    main()
