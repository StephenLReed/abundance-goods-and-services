"""Paid household cohorts, qualification programmes and scope-specific replays."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START,TARGET,YEARS=2027,2036,10
DISCOUNT=.12
CASES=(
    ("base","base",.17,.95,1.11,1,2045),("central","central",.11,1,1,1,2035),
    ("series_high","series",.08,1,.95,1,2033),("central_weak_willingness","central",.19,.87,1.17,.58,2039),
    ("central_manual","central",.11,1,1.055,1,2045),("series_manual","series",.08,1,1.07,1,2045),
)


def load(file):
    with (HERE/file).open(newline="") as f:
        for row in DictReader(f):
            yield {key:decode(key,value) for key,value in row.items()}


def decode(key,value):
    if key in {"offer","unit","case"}:
        return value
    if "|" in value:
        return [int(n) for n in value.split("|")]
    return float(value) if "." in value else int(value)


def commercial(offers):
    for row in offers:
        first=row["opening_year"]
        term=dict(first_year=first,operating_years=YEARS,discount_rate=DISCOUNT,working_capital_fraction_of_revenue=.07)
        offs=first-START
        for label,branch,churn,fee,cost,interest,ready in CASES:
            raw=row[f"{branch}_us"][offs:]
            raw += [round(raw[-1]*1.08**n) for n in range(1,offs+1)]
            offer={**row,"central_us_new":raw,"fixed_opex_annual_growth":.025}
            settings=dict(churn=churn,price_multiplier=fee,cost_multiplier=cost,new_account_multiplier=interest)
            us,export=plan_account_sales(offer,settings,YEARS)
            for i,(u,x) in enumerate(zip(us,export)):
                year=first+i
                has_robot=year>=ready
                cap=row["manual_yearly_capacity"]+has_robot*row["qualified_extra_yearly_capacity"]
                if not has_robot:
                    available=1-row["robot_dependent_new_account_fraction"]
                    u,x=round(u*available),round(x*available)
                if u+x>cap:
                    u=min(u,round(cap*u/(u+x)))
                    x=min(x,cap-u)
                us[i],export[i]=u,x
            for record in simulate(term,offer,settings,us,export):
                yield {"offer":row["offer"],"case":label,**record}


def markets(offers):
    for r in offers:
        u,x,f=(r[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=r["offer"],unit=r["unit"],us_serviceable_households=u,global_serviceable_households=u+x,
                   us_annual_tam=u*f,world_annual_tam_at_modeled_fees=round((u+x*r["export_price_fraction"])*f))


def adoption():
    for name,existing_stock,pct_hands,pct_daily_pet_coordination,human_share in (
        ("evidence_base",79900000,.0014,.28,.86),("current_central",79900000,.0048,.42,.79),
        ("manufacturing_high_conditional",79900000,.70,.20,.34),
        ("high_lower_owner_interest",79900000,.70,.10,.47)):
        installed=round(existing_stock*pct_hands)
        coordinated=round(installed*pct_daily_pet_coordination)
        yield dict(case=name,us_household_pet_stock_hypothesis=existing_stock,assumed_hand_penetration=pct_hands,
                   household_hands_in_pet_homes_if_equal_penetration=installed,regular_integration_fraction=pct_daily_pet_coordination,
                   coordinated_household_target=coordinated,
                   coordinated_households_still_using_professional_human_work=round(human_share*coordinated))


def audited_delivery(cases):
    for p in cases:
        cumulative=peak=pv=0
        first=p["first_service"]
        for year in range(START,first+YEARS):
            elapsed=max(0,year-first+1)
            ramp=min(1,elapsed/(TARGET-first+1))
            sites=round(p["home_sites_2036"]*ramp)
            same=round(p["full_core_home_target"]*max(0,(ramp-.25)/.75))
            expanded=round(p["expanded_home_target"]*max(0,(ramp-.25)/.75))
            controlled=round(p["controlled_walk_home_target"]*ramp)
            public=round(p["public_home_target"]*max(0,(ramp-.25)/.75))
            other=round(p["indoor_other_core_sites"]*ramp)
            validations=round(p["exam_validation_animals_target"]*ramp)
            visits=round(p["field_vet_visits_target"]*ramp)
            # The three indoor families include grooming, cleanup and observation in the study workload.
            # In base, only cleanup and observation use appropriately accepted machines.
            audited_families=2 if p["case"]=="base" else 3
            jobs=(other*audited_families+controlled+2*expanded)*p["scheduled_jobs_per_home_family"]
            variable=jobs*p["per_job_cost"]+validations*p["per_exam_validation_cost"]+visits*p["per_field_vet_cost"]
            reduction=.06 if year>=p["robot_start"] else 0
            direct=round(variable*(1-reduction))
            development=round(p["initial_validation_and_integration"]/(first-START)) if year<first else 0
            total=direct+development+p["annual_oversight"]+sites*p["site_cost"]
            sponsor=round(p["sponsor_fraction"]*total)
            residual=total-sponsor
            cumulative-=residual
            peak=max(peak,-cumulative)
            pv-=residual/(1+DISCOUNT)**(year-START)
            yield dict(case=p["case"],year=year,service_year=elapsed,home_sites=sites,
                       independent_provider_offerings_target=p["independent_offerings"] if sites else 0,
                       same_home_core_target=same,expanded_home_target=expanded,controlled_walk_home_target=controlled,
                       public_route_home_target=public,veterinary_validation_animals=validations,field_exam_visits=visits,
                       scheduled_original_job_target=jobs,operational_scope_and_training=direct,
                       development=development,programme_cost=total,assumed_partner_funding=sponsor,
                       unfunded=residual,real_discounted_cash_after_partner=round(pv),peak_residual_funding=peak)


def main():
    offers=list(load("offers.csv"))
    cash=list(commercial(offers))
    audited=list(audited_delivery(load("programme.csv")))
    output=dict(approved_forecast=list(engineering.forecast()),traction=list(engineering.traction()),
                first_job_reliability=list(engineering.first_pass()),referral_load=list(engineering.screening()),
                coordinated_adoption=list(adoption()),commercial_markets=list(markets(offers)),commercial_cash=cash,
                commercial_2036=[r for r in cash if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in cash if r["operating_year"]==10],
                programmed_qualification=audited,qualification_2036=[r for r in audited if r["year"]==TARGET])
    for name,data in output.items():
        write_rows(HERE/"projections"/(name+".csv"),data)


if __name__=="__main__":
    main()
