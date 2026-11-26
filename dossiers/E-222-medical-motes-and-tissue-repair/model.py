"""Replay regulated adoption timing, conditional programme costs and adjacent products."""

from csv import DictReader
from datetime import date
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START,TARGET,YEARS=2027,2036,10
DISC=.12
CASES=(
    ("base","base",.15,.94,1.10,1,False),("central","central",.11,1,1,1,False),
    ("adjacent_upside","high",.09,1,.97,1,False),("central_tight_purchasing","central",.17,.91,1.17,.60,False),
    ("central_delayed_physical_automation","central",.11,1,1.065,1,True),
    ("upside_delayed_physical_automation","high",.09,1,1.045,1,True),
)


def load(file):
    with (HERE/file).open(newline="") as f:
        for row in DictReader(f):
            yield {k:parse(k,v) for k,v in row.items()}


def parse(k,v):
    if k in {"case","offer","unit"}:
        return v
    if "|" in v:
        return [int(x) for x in v.split("|")]
    return float(v) if "." in v else int(v)


def markets(offers):
    for p in offers:
        u,x,fee=(p[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=p["offer"],unit=p["unit"],eligible_us_accounts=u,eligible_global_accounts=u+x,
                   us_tam=u*fee,global_tam=round(fee*(u+x*p["export_price_fraction"])))


def adjacent(offers):
    for o in offers:
        first=o["opening_year"]
        offset=first-START
        term=dict(first_year=first,operating_years=YEARS,discount_rate=DISC,working_capital_fraction_of_revenue=.105)
        for label,branch,churn,price,cost,conv,manual in CASES:
            schedule=o[f"{branch}_us"][offset:]
            schedule += [round(schedule[-1]*1.075**year) for year in range(1,offset+1)]
            use={**o,"central_us_new":schedule,"fixed_opex_annual_growth":.026}
            settings=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conv)
            us,xp=plan_account_sales(use,settings,YEARS)
            if manual:
                frac=1-o["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-first),YEARS):
                    us[i],xp[i]=round(us[i]*frac),round(xp[i]*frac)
            for r in simulate(term,use,settings,us,xp):
                yield {"offer":o["offer"],"case":label,**r}


def from_integer(ymd):
    if ymd==0:
        return None
    return date(ymd//10000,(ymd//100)%100,ymd%100)


def indicative_clinical_capital(cases):
    for x in cases:
        first=x["first_service"]
        organs=x["declared_organ_systems"]
        condition=(from_integer(x["evidence_gate"]),from_integer(x["marketing_gate"]))
        gate=max(condition) if all(condition) else None
        running=pv=peak=0
        trial_begin=first+1
        enrollment_start=date(trial_begin+1,1,1)
        freeze=condition[0]
        last_enrollment=(freeze.replace(year=freeze.year-1, day=28)
                         if freeze and (freeze.month,freeze.day)==(2,29) else
                         freeze.replace(year=freeze.year-1) if freeze else date(trial_begin+3,12,31))
        eligible_enrollment_days=max(0,(last_enrollment-enrollment_start).days+1)
        trial_total=x["comparative_patients_per_organ"]*organs
        prior_comparative=0
        for year in range(START,first+YEARS):
            began=max(0,year-first+1)
            days_in_year=(date(year+1,1,1)-date(year,1,1)).days
            eligible_days=max(0,(date(year+1,1,1)-max(gate,date(year,1,1))).days) if gate else 0
            centers=x["available_centers_first_qualified_year"] if eligible_days else 0
            per_organ=round(eligible_days/days_in_year*12*centers*x["post_gate_monthly_bookings_at_each_center"]
                            *x["paid_indicated_conversion"])
            ordinary=per_organ*organs
            feasibility=x["feasibility_patients"]*organs if year==trial_begin else 0
            in_window=lambda day:min(eligible_enrollment_days,max(0,(day-enrollment_start).days))
            comparative=(trial_total*in_window(date(year+1,1,1))//eligible_enrollment_days
                         -trial_total*in_window(date(year,1,1))//eligible_enrollment_days) if eligible_enrollment_days else 0
            prep=round(x["qualification_and_platform_capex"]/(first-START)) if year<first else 0
            sponsorship=x["annual_quality_and_oversight"]+centers*organs*x["annual_maintenance_at_each_center"]
            trial_cost=round(feasibility*x["cost_per_feasibility_patient"]
                             +(.65*comparative+.35*prior_comparative)*x["cost_per_comparative_patient"])
            prior_comparative=comparative
            factory_factor=.91 if year>=x["qualified_factory_robot_year"] else 1
            postmarket_cost=round(ordinary*(x["cost_per_postmarket_patient"]+x["kit_per_patient"]*factory_factor))
            gross=prep+sponsorship+trial_cost+postmarket_cost
            receipts=ordinary*x["cash_price_per_paid_case"]
            partner=round(max(0,gross-receipts)*x["partner_share"])
            cost_left=gross-receipts-partner
            running-=cost_left
            peak=max(peak,-running)
            pv-=cost_left/(1+DISC)**(year-START)
            yield dict(case=x["case"],year=year,operating_year=began,label_and_evidence_gate=gate.isoformat() if gate else "",
                       authorized_calendar_days_target=eligible_days,ordinary_independent_centers_per_indication=centers,
                       last_possible_enrollment_for_year_of_persistence=last_enrollment.isoformat() if trial_total else "",
                       planned_feasibility_enrollments=feasibility,planned_comparative_enrollments=comparative,
                       distinct_comparative_datasets_per_indication_target=x["independent_comparative_datasets_per_organ"],
                       modeled_indicated_paid_patients_per_organ=per_organ,modeled_indicated_paid_all_organs=ordinary,
                       modeled_paid_gate_for_each_organ=centers>=10 and per_organ>=1000,
                       strict_action_target=bool(x["direct_and_untethered"] and eligible_days),
                       capital_and_qualification=prep,annual_quality_and_center_cost=sponsorship,
                       trial_and_followup_cost=trial_cost,kit_and_case_cost=postmarket_cost,total_expense=gross,
                       manufacturer_cash_receipts=receipts,partner_funding_assumed=partner,uncovered_cost=cost_left,
                       cumulative_cash_gap=peak,discounted_residual_cash=round(pv))


def main():
    offers=list(load("offers.csv"))
    market=list(adjacent(offers))
    trials=list(indicative_clinical_capital(load("programme.csv")))
    results=dict(approved_forecast=list(engineering.approved_forecasts()),original_timing=list(engineering.original_timing()),
                 rare_events=list(engineering.numerical_checks()),site_capacity=list(engineering.site_capacity()),
                 payer_sensitivity=list(engineering.procurement()),market=list(markets(offers)),commercial_cash=market,
                 commercial_2036=[r for r in market if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in market if r["operating_year"]==10],clinical_funded=trials,
                 paid_years=[r for r in trials if r["year"] in (2035,2036)],
                 clinical_year_10=[r for r in trials if r["operating_year"]==10])
    for k,rows in results.items():
        write_rows(HERE/"projections"/(k+".csv"),rows)


if __name__=="__main__":
    main()
