"""Replay rare-indication operations, financing and independently priced service products."""

from csv import DictReader
from datetime import date
from math import ceil
from pathlib import Path
import sys

import engineering as e

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START,TARGET,N=2027,2036,10
CUT=date(2036,9,30)
RATE=.12
CASES=(
    ("base","base",.15,.95,1.11,1,False),("central","central",.11,1,1,1,False),
    ("adjacent_high","high",.09,1,.98,1,False),("central_payer_bottleneck","central",.17,.91,1.18,.61,False),
    ("central_late_physical_automation","central",.11,1,1.06,1,True),
    ("upside_late_physical_automation","high",.09,1,1.045,1,True),
)


def load(name):
    with (HERE/name).open(newline="") as f:
        for row in DictReader(f):
            yield {k:read(k,v) for k,v in row.items()}


def read(key,val):
    if key in {"offer","unit","case"}:
        return val
    if "|" in val:
        return [int(x) for x in val.split("|")]
    return float(val) if "." in val else int(val)


def market(offers):
    for p in offers:
        u,x,fee=(p[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=p["offer"],unit=p["unit"],us_accounts=u,global_accounts=u+x,annual_us_tam=u*fee,
                   annual_global_tam=round(fee*(u+x*p["export_price_fraction"])))


def adjacent(offers):
    for p in offers:
        first=p["opening_year"]
        offset=first-START
        term=dict(first_year=first,operating_years=N,discount_rate=RATE,working_capital_fraction_of_revenue=.09)
        for name,branch,churn,price,cost,conversion,manual in CASES:
            plan=p[f"{branch}_us"][offset:]
            plan += [round(plan[-1]*1.065**i) for i in range(1,offset+1)]
            offer={**p,"central_us_new":plan,"fixed_opex_annual_growth":.025}
            scenario=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            u,x=plan_account_sales(offer,scenario,N)
            if manual:
                for i in range(max(0,2033-first),N):
                    remain=1-p["robot_dependent_new_account_fraction"]
                    u[i],x[i]=round(u[i]*remain),round(x[i]*remain)
            for record in simulate(term,offer,scenario,u,x):
                yield {"offer":p["offer"],"case":name,**record}


def as_date(ymd):
    return date(ymd//10000,ymd//100%100,ymd%100) if ymd else None


def projects(cases):
    for p in cases:
        first=p["first_service"]
        consent=p["preregistered_trial_enrollment_fraction"]
        centers=p["network_centers"]
        visitors=p["network_observed_eligible_patients_per_center_year"]
        cap=centers*visitors
        eligible=p["eligible_resident_population_per_track"]
        required=max(10,ceil(.10*eligible)) if eligible<1000 else 100
        branches=p["prospective_indication_tracks"]
        evidence=as_date(p["independent_evidence_release_yyyymmdd"])
        access=as_date(p["ordinary_access_yyyymmdd"])
        gate=max(evidence,access) if evidence and access else None
        # Apply the stricter one-year observation window to all programme accruals.
        last_trial_year=evidence.year-2 if evidence else TARGET-1
        still_to_enroll=p["total_original_comparative_allocations_per_track"]
        cum=pv=peak=original_access=access_all_years=0
        previous_trial=0
        for year in range(START,first+N):
            duration=max(0,year-first+1)
            begin=date(year,1,1)
            end=date(year,12,31)
            calendar_days=(end-begin).days+1
            this_collected=max(0,(end-max(begin,gate)).days+1) if gate else 0
            scored_days=max(0,(min(end,CUT)-max(begin,gate)).days+1) if gate else 0
            audited_sites=centers if duration else 0
            annual_trial=(min(still_to_enroll,round(cap*consent)) if first<=year<=last_trial_year else 0)
            still_to_enroll-=annual_trial
            # Authorizations do not fill appointments. Apply a separate planning conversion for ordinary care.
            conversion=min(.82,.46+.04*p["signed_payer_regions"])
            forecast_gated=bool(gate and not still_to_enroll and p["confirmed_restoration_tracks_target"])
            eligible_nontrial_stock=max(0,eligible-p["total_original_comparative_allocations_per_track"]-access_all_years)
            exposure=min(eligible_nontrial_stock,round(cap*conversion*this_collected/calendar_days)) if forecast_gated else 0
            counted=min(exposure,round(cap*conversion*scored_days/calendar_days)) if forecast_gated else 0
            original_access+=counted
            access_all_years+=exposure
            service_count=exposure*p["confirmed_restoration_tracks_target"]
            prep=round(p["preparation_capital"]/(first-START)) if year<first else 0
            trial=round((.72*annual_trial+.28*previous_trial)*p["per_comparative_patient"]*branches)
            previous_trial=annual_trial
            access_cost=round(service_count*p["per_access_patient"]*(.94 if year>=p["qualified_automation_year"] else 1))
            fixed=p["annual_fixed"]+audited_sites*p["site_per_year"]
            budget=prep+trial+access_cost+fixed
            receipts=service_count*p["contract_net_receipt_per_completed_patient"]
            sponsor=round(max(0,budget-receipts)*p["partner_fraction"])
            gap=budget-receipts-sponsor
            cum-=gap
            peak=max(peak,-cum)
            pv-=gap/(1+RATE)**(year-START)
            yield dict(case=p["case"],year=year,service_year=duration,independent_sites_target=audited_sites,
                       comparative_allocations_per_track=annual_trial,
                       shortfall_against_trial_enrollment_target=still_to_enroll,
                       elig_population_per_track=eligible,required_distinct_for_access=required,
                       both_gates_target_date=gate.isoformat() if gate else "",payer_regions_target=p["signed_payer_regions"],
                       new_protocol_completions_per_approved_track=exposure,completions_counted_per_track_in_scored_window=counted,
                       cumulative_distinct_access_per_track_target=original_access,
                       lifetime_nontrial_completions_in_fixed_eligible_stock=access_all_years,
                       ordinary_access_numeric_gate_target_met=original_access>=required and audited_sites>=3,
                       literal_reversal_sequence_target_met=bool(p["full_E080_parent_verified"] and p["reversal_syndrome_attribution_verified"]
                                                                 and original_access>=required),
                       predeployment_capital=prep,comparative_trials_and_followup=trial,
                       contracted_access_delivery=access_cost,total_expense=budget,net_receipts=receipts,
                       assumed_partner_funding=sponsor,uncovered=gap,peak_residual_funding=peak,
                       discounted_cash_after_partner=round(pv))


def main():
    p=list(load("offers.csv"))
    output=list(adjacent(p));funded=list(projects(load("programme.csv")))
    raw=list(load("historical_approvals.csv"))
    history=list(e.historical_trends([(r["year"],r["orphan"]) for r in raw]))
    results=dict(approved_forecast=list(e.original_forecast()),historical_fit_sensitivity=history,
                 study_and_center_accrual=list(e.enrollment()),
                 responder_design=list(e.responder_shape()),candidate_dependence=list(e.portfolio()),markets=list(market(p)),
                 commercial_cash=output,commercial_2036=[r for r in output if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in output if r["operating_year"]==N],
                 funded_programme=funded,access_by_cutoff=[r for r in funded if r["year"]==TARGET],
                 funded_year_10=[r for r in funded if r["service_year"]==N])
    for name,data in results.items():
        write_rows(HERE/"projections"/(name+".csv"),data)


if __name__=="__main__":
    main()
