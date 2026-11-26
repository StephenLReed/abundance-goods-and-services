"""Replay separate species stocks, qualification funding and household service accounts."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START,TARGET,YEARS=2027,2036,10
RATE=.12
STOCK={"cat":46000000,"dog":58900000}
CASES=(
    ("base","base",.155,.94,1.09,1,False),("central","central",.11,1,1,1,False),
    ("adjacent_upside","high",.09,1,.97,1,False),("central_low_conversion","central",.17,.91,1.16,.62,False),
    ("central_late_robotics","central",.11,1,1.05,1,True),("upside_late_robotics","high",.09,1,1.035,1,True),
)


def load(file):
    with (HERE/file).open(newline="") as f:
        for row in DictReader(f):
            yield {key:parse(key,value) for key,value in row.items()}


def parse(key,value):
    if key in {"offer","unit","case"}:
        return value
    if "|" in value:
        return [int(x) for x in value.split("|")]
    return float(value) if "." in value else int(value)


def markets(offers):
    for r in offers:
        u,e,f=(r[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=r["offer"],unit=r["unit"],eligible_us_accounts=u,eligible_global_accounts=u+e,
                   us_annual_tam=u*f,global_annual_tam=round((u+e*r["export_price_fraction"])*f))


def commercial(offers):
    for o in offers:
        first=o["opening_year"]
        offset=first-START
        term=dict(first_year=first,operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.075)
        for case,branch,churn,price,cost,conv,manual in CASES:
            plan=o[f"{branch}_us"][offset:]
            plan += [round(plan[-1]*1.07**y) for y in range(1,offset+1)]
            current={**o,"central_us_new":plan,"fixed_opex_annual_growth":.025}
            settings=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conv)
            us,exp=plan_account_sales(current,settings,YEARS)
            if manual:
                remaining=1-o["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-first),YEARS):
                    us[i],exp[i]=round(us[i]*remaining),round(exp[i]*remaining)
            for r in simulate(term,current,settings,us,exp):
                yield {"offer":o["offer"],"case":case,**r}


def programme(cases):
    for p in cases:
        first=p["first_service"]
        clear=p["commercial_line_clearance_year"]
        total_pv=running=peak=0
        cat=dog=0
        for year in range(START,first+YEARS):
            operating=max(0,year-first+1)
            progress=min(1,operating/(TARGET-first+1))
            sites,animals,homes,adults=(round(p[k]*progress) for k in
                                      ("comparison_sites","annual_behavior_cases","annual_exposure_homes","annual_adults"))
            new_cat=new_dog=0
            if clear and year>=clear:
                if year==clear:
                    cat=round(STOCK["cat"]*p["initial_cat_share"])
                    dog=round(STOCK["dog"]*p["initial_dog_share"])
                new_cat,new_dog=(p["yearly_new_cat_homes"],p["yearly_new_dog_homes"])
                cat=min(STOCK["cat"],round(cat*(1-p["annual_active_turnover"]))+new_cat)
                dog=min(STOCK["dog"],round(dog*(1-p["annual_active_turnover"]))+new_dog)
            clinical=animals*p["per_behavior"]+homes*p["per_exposure_home"]+adults*p["per_clinical_adult"]
            placement=(new_cat+new_dog)*p["per_new_home_verification"]
            survey_cat=p["ownership_sample_cat"] if year>=2035 else 0
            survey_dog=p["ownership_sample_dog"] if year>=2035 else 0
            survey=(survey_cat+survey_dog)*p["representative_response_cost"]
            direct=round((clinical+placement)*(1-(.055 if year>=p["automation_year"] else 0)))+survey
            progress_capital=round(p["known_release_program_development"]/(first-START)) if year<first else 0
            site_cost=p["fixed_annual"]+sites*p["per_site"]
            cost=site_cost+direct+progress_capital
            partner=round(cost*p["sponsor_fraction"])
            gap=cost-partner
            running-=gap
            peak=max(peak,-running)
            total_pv-=gap/(1+RATE)**(year-START)
            yield dict(case=p["case"],year=year,service_year=operating,planned_sites=sites,
                       behavior_animals_annual=animals,homes_sampled_annual=homes,clinical_adults_annual=adults,
                       qualifying_cat_new_households_capacity=new_cat,qualifying_dog_new_households_capacity=new_dog,
                       modeled_qualified_cat_stock=cat,modeled_qualified_dog_stock=dog,
                       cat_stock_share=round(cat/STOCK["cat"],6),dog_stock_share=round(dog/STOCK["dog"],6),
                       representative_cat_ownership_responses=survey_cat,representative_dog_ownership_responses=survey_dog,
                       ownership_survey_budget=survey,
                       case_and_placement_operating_cost=direct,site_and_fixed_cost=site_cost,qualification_capex=progress_capital,
                       total_cost=cost,assumed_partner_cost_share=partner,uncovered=gap,
                       residual_discounted_cash=round(total_pv),peak_residual_cash_need=peak)


def main():
    offers=list(load("offers.csv"))
    programmes=list(programme(load("programme.csv")))
    annual=list(commercial(offers))
    outputs=dict(approved_forecast=list(engineering.forecast()),exposure_balance=list(engineering.exposure_source()),
                 reference_species_thresholds=list(engineering.source_stock()),placement_distribution=list(engineering.distribution()),
                 independent_measurement_sizing=list(engineering.measurement_sizing()),
                 commercial_markets=list(markets(offers)),commercial_cash=annual,
                 commercial_2036=[r for r in annual if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in annual if r["operating_year"]==10],
                 programme_cash=programmes,programme_2035_36=[r for r in programmes if r["year"] in (2035,2036)])
    for name,rows in outputs.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
