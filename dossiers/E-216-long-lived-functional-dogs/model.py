"""Cost the original-birth evidence programme separately from sales of clinical tools."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

START,TARGET,YEARS=2027,2036,10
TERM=dict(first_year=START,operating_years=YEARS,discount_rate=.12,working_capital_fraction_of_revenue=.08)
CASES=(
    ("base","base",.15,.93,1.10,1,False),
    ("central","central",.11,1,1,1,False),
    ("adjacent_expansion","expansion",.09,1,.97,1,False),
    ("central_weak_referrals","central",.17,.92,1.16,.61,False),
    ("central_manual_physical_work","central",.11,1,1.06,1,True),
    ("expansion_manual_physical_work","expansion",.09,1,1.04,1,True),
)


def load(file):
    with (HERE/file).open(newline="") as stream:
        for row in DictReader(stream):
            yield {key: decode(key,val) for key,val in row.items()}


def decode(key,value):
    if key in {"offer","unit","case"}:
        return value
    if "|" in value:
        return [int(p) for p in value.split("|")]
    return float(value) if "." in value else int(value)


def markets(offers):
    for row in offers:
        u,x,fee=(row[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=row["offer"],unit=row["unit"],us_eligible_accounts=u,global_eligible_accounts=u+x,
                   us_annual_tam=u*fee,global_annual_tam=round((u+x*row["export_price_fraction"])*fee))


def commercial(offers):
    for row in offers:
        for case,branch,churn,price,cost,conversion,manual in CASES:
            offer={**row,"central_us_new":row[f"{branch}_us"],"fixed_opex_annual_growth":.024}
            setting=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us,export=plan_account_sales(offer,setting,YEARS)
            if manual:
                share=1-row["robot_dependent_new_account_fraction"]
                for i in range(6,YEARS):
                    us[i],export[i]=round(us[i]*share),round(export[i]*share)
            for record in simulate(TERM,offer,setting,us,export):
                yield {"offer":row["offer"],"case":case,**record}


def research(plans):
    for p in plans:
        cumulative = peak = npv = 0
        for y in range(START,p["first_service"]+YEARS):
            elapsed=y-p["first_service"]+1
            ramp=min(1,max(0,elapsed/(TARGET-p["first_service"]+1)))
            sites=round(p["sites_2036"]*ramp)
            births=round(p["birth_records_2036"]*ramp)
            new_birth_records=max(0,births-round(p["birth_records_2036"]*max(0,ramp-1/(TARGET-p["first_service"]+1)))) if y<=TARGET else 0
            old=round(p["ordinary_enrollments_2036"]*ramp)
            tail=round(p["independently_confirmed_tail_2036"]*ramp)
            at_30=p["cohort30_target"] if y==TARGET else 0
            in_four_domains=p["cohort_young_target"] if y==TARGET else 0
            assert 0 <= in_four_domains <= at_30 <= births
            ceiling=p["already_alive_or_unresolved_upper_share_for_condition"]
            direct=(new_birth_records*p["records_cost"]+.10*(births-new_birth_records)*p["records_cost"]
                    +old*p["per_ordinary_assessed_dog"]+tail*p["per_tail_case"]
                    +at_30*(2*p["per_ordinary_assessed_dog"]+110))
            automate=p["robot_reducible_fraction"]*.24 if y>=p["robot_available"] else 0
            variable=round(direct*(1-automate))
            development=round(p["development_and_validation"]/(p["first_service"]-START)) if elapsed<=0 else 0
            fixed=sites*p["each_site_fixed"]+175000
            cost=variable+development+fixed
            partner=round(cost*p["sponsor_share"])
            unfunded=cost-partner
            cumulative-=unfunded
            npv-=unfunded/(1+TERM["discount_rate"])**(y-START)
            peak=max(peak,-cumulative)
            yield dict(case=p["case"],year=y,service_year=max(0,elapsed),documented_original_birth_records=births,
                       original_at_cutoff_ceiling_assumption=ceiling if ceiling>=0 else "",
                       active_clinic_sites=sites,prospective_comparator_sites=round(p["midlife_comparator_sites"]*ramp),
                       ordinary_older_dogs_assessed_target=old,possible_tail_followups_target=tail,
                       independently_verified_age30_records_target=p["pass30_target"] if y==TARGET else 0,
                       verified_age34_function_target=p["pass34_young_target"] if y==TARGET else 0,
                       verified_age40_target=p["pass40_target"] if y==TARGET else 0,
                       verified_survivors_30_target=at_30,four_domain_survivors_target=in_four_domains,
                       conditional_shared_benefit_work=variable,development=development,site_opportunity_and_overhead=fixed,
                       total_cost=cost,sponsor_allocation_needed=partner,uncovered=unfunded,
                       recurring_cash_after_sponsor=cumulative,discounted_cash_after_sponsor=round(npv),
                       peak_remaining_cash=peak)


def main():
    offers=list(load("offers.csv"))
    cash=list(commercial(offers))
    plans=list(research(load("programme.csv")))
    outputs=dict(original_forecast=list(engineering.approved_forecast()),survivor_sensitivity=list(engineering.survivorship()),
                 confidence_thresholds=list(engineering.cohort_counts()),study_design_sizing=list(engineering.study_sizing()),
                 market=list(markets(offers)),commercial_cash=cash,
                 commercial_summary=[r for r in cash if r["calendar_year"]==TARGET],funded_evidence=plans,
                 funded_evidence_2036=[r for r in plans if r["year"]==TARGET],
                 funded_evidence_year_10=[r for r in plans if r["service_year"]==10])
    for name,records in outputs.items():
        write_rows(HERE/"projections"/(name+".csv"),records)


if __name__=="__main__":
    main()
