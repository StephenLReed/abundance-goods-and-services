#!/usr/bin/env python3
"""Replay adjunct evidence and clinical, commercial and public purchasing cases."""

from csv import DictReader
import json
from pathlib import Path
import sys

from adjunct import outcome_metrics

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
sys.path.insert(0,str(HERE.parent/"E-079-aging-maintenance"))
from contract_model import write_rows
from evidence_model import dated,inherit,serial


def upstream_results():
    path=HERE.parent/"E-080-aging-reversal"/"projections"/"reversal_outcomes.csv"
    with path.open() as stream:
        return {row["case"]:row for row in DictReader(stream)}


def market_volume(config, upstream):
    limits=config["market"]
    eligible=limits["us_eligible_older_adults"]
    for label,fraction in (("supervised_clinic",.37),("clinician_linked_hybrid",.48),("mobile_specialist",.15)):
        channel=limits["channels"][label]
        tam=round(eligible*limits["annual_committed_fraction"]*fraction)
        sam=round(tam*limits["serviceable_fraction"])
        yield {"channel":label,"annual_us_tam_participants":tam,"annual_us_sam_participants":sam,
               "usd_tam_at_list":tam*channel["annual_price"],"usd_sam_at_list":sam*channel["annual_price"]}
    courses=int(upstream["deduplicated_completed"])
    p=limits["channels"]["systemic_post_restoration"]["annual_price"]
    eligible_after=round(courses*config["adjunct"]["safe_to_enroll"])
    yield {"channel":"systemic_post_restoration","annual_us_tam_participants":courses,"annual_us_sam_participants":eligible_after,
           "usd_tam_at_list":p*courses,"usd_sam_at_list":p*eligible_after}


def finance(config, upstream, trial_status):
    m=config["market"]
    a=config["adjunct"]
    base=int(upstream["deduplicated_completed"]) if trial_status=="passes" and upstream["systemic_three_year"]=="passes" else 0
    approved=round(base*a["safe_to_enroll"])
    ready=round(approved*a["referral_availability"]*a["acceptance"])
    annual,display,operations,appropriations=[],[],[],[]
    for name,s in inherit(m["cases"]).items():
        cohort_rows=[]
        npv=accum=-s["startup"]
        funding=s["startup"]
        former_wc=0
        for ix,ramp in enumerate(m["scale"]):
            year=m["first_year"]+ix
            phase=year-a["routine_launch_year"]
            special_active=round(ready*s.get("scope_closure_fraction",1)*ramp) if s["adjunct"] and phase>=0 else 0
            special_completed=round(ready*s.get("scope_closure_fraction",1)*m["scale"][ix-1]*a["year_one_completes_fraction"]) if s["adjunct"] and phase>0 else 0
            year_fraction=a["first_year_fraction"] if phase==0 else 1
            reserve=m["employer_and_public_funding_ratio"]
            amounts=[round(n*ramp) for n in s["ordinary"]]+[special_active]
            revenue=operating=public_buy=0
            for i,((label,k),us) in enumerate(zip(m["channels"].items(),amounts,strict=True)):
                export=round(us*s["export_share"]) if year>=2035 and i<3 else 0
                fractions=year_fraction if i==3 else 1
                patient_years=(us+export)*fractions
                receipt=round((us+export*.84)*fractions*k["annual_price"])
                labor=k["field_robot"] if year>=s["robot_year"] else k["field_staff"]
                cash_cost=round(patient_years*(k["direct_cost"]+labor)*s["cost_scale"])
                public=round(us*fractions*k["annual_price"]*k["covered_share"])
                sessions=round(patient_years*a["planned_sessions_per_week"]*a["delivery_weeks"])
                operations.append({"case":name,"year":year,"channel":label,"us_clients":us,"export_clients":export,
                                   "finished_12_month_adjunct_return":special_completed if i==3 else "",
                                   "individual_session_equivalents":sessions,
                                   "supervision_group_slot_equivalents":round(sessions/k["adults_per_group"]),
                                   "billed_revenue":receipt,"direct_cost":cash_cost,"gross_contribution":receipt-cash_cost,
                                   "domestic_covered_route_invoices":public})
                revenue+=receipt
                operating+=cash_cost
                public_buy+=public
            fixed=round(s["fixed"]*1.065**ix*s["cost_scale"])
            cap=round(.027*revenue)
            wc=round(m["working_capital_share"]*revenue)
            cash=revenue-operating-fixed-cap-(wc-former_wc)
            former_wc=wc
            accum+=cash
            funding=max(funding,-accum)
            npv+=cash/(1+m["discount"])**(ix+1)
            record={"case":name,"year":year,"us_ordinary_clients":sum(amounts[:3]),"us_adjunct_clients":amounts[3],
                    "us_adjunct_full_12_month_completions":special_completed,
                    "revenue":revenue,"direct_cost":operating,"fixed_opex":fixed,"ongoing_capex":cap,"working_capital":wc,
                    "cash_before_tax_financing":cash,"cumulative_cash":accum,"maximum_cash_deficit":funding,"npv":round(npv)}
            cohort_rows.append(record)
            ceiling=round(public_buy*reserve)
            appropriations.append({"case":name,"year":year,"covered_buyer_invoice":public_buy,
                                   "concept_sponsor_authority":ceiling,"covered_finance_gap":public_buy-ceiling})
        annual.extend(cohort_rows)
        point=next(r for r in cohort_rows if r["year"]==2036)
        display.append({**point,"ten_year_peak_deficit":cohort_rows[-1]["maximum_cash_deficit"],"ten_year_npv":cohort_rows[-1]["npv"]})
    return annual,display,operations,appropriations


def sponsor(config):
    r=config["sponsor_research"]
    annual,summary=[],[]
    for name,(people,fixed) in r["cases"].items():
        rows=[]
        for i in range(r["years"]):
            year=r["year0"]+i
            enrollment=people if year==r["start_year"] else 0
            followup=people if year==r["start_year"]+1 else 0
            operations=round(fixed*(.073,.085,.105,.13,.19,.19,.12,.053,.032,.022)[i])
            cost=enrollment*r["cost_per_participant"]+followup*r["followup_per_participant"]+operations
            rows.append({"case":name,"year":year,"people_newly_enrolled":enrollment,"people_at_one_year":followup,
                         "protocol_quality_and_delivery_opex":operations,"cash_needed":cost})
        annual.extend(rows)
        summary.append({"case":name,"total_ten_years":sum(r["cash_needed"] for r in rows),
                        "present_cost":round(sum(v["cash_needed"]/(1+r["discount"])**(i+1) for i,v in enumerate(rows)))})
    return annual,summary


def main():
    c=json.loads((HERE/"assumptions.json").read_text())
    read=upstream_results()
    gates,trials,points=[],[],[]
    for name,plan in inherit(c["profiles"]).items():
        if plan["trial_start"]>plan["last_enrolled"]:
            raise ValueError(f"Last enrollee precedes the first start in {name}")
        completed=dated(serial(plan["last_enrolled"])+12)
        source=read[plan["e080"]]
        r,t,p=outcome_metrics(name,plan,c,source["systemic_three_year"],completed)
        gates.append({**r,"first_trial_start":plan["trial_start"],"last_enrolled":plan["last_enrolled"],
                      "combined_d246_mechanism_and_market":r["main_adjudication"]==source["full_d246_with_service"]=="passes"})
        trials.extend(t)
        points.extend(p)
    scoped=read[c["adjunct"]["upstream_outcome"]]
    high=next(r for r in gates if r["case"]=="depicted_high")
    cash,summary,channels,public=finance(c,scoped,high["main_adjudication"])
    research,trial_cash=sponsor(c)
    for file,rows in {"outcomes":gates,"trial_integrity":trials,"group_contrasts":points,"market_size":list(market_volume(c,scoped)),
                      "annual_business":cash,"business_summary":summary,"delivery_and_cost":channels,
                      "public_and_covered_annual":public,"research_annual":research,"research_summary":trial_cash}.items():
        write_rows(HERE/"projections"/f"{file}.csv",rows)
    for r in gates:
        print(r["case"],r["main_adjudication"],r["last_completed_12_month_exam"])


if __name__=="__main__":
    main()
