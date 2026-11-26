"""Replay field verification budgets and product economics independently."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START,TARGET,TEN=2027,2036,10
RATE=.12
SCENARIOS=(
    ("base","base",.155,.94,1.11,1,False),("central","central",.105,1,1,1,False),
    ("adjacent_high","high",.085,1,.97,1,False),("central_slow_specification","central",.18,.91,1.165,.58,False),
    ("central_manual","central",.105,1,1.07,1,True),("high_manual","high",.085,1,1.045,1,True),
)


def load(file):
    with (HERE/file).open(newline="") as f:
        for row in DictReader(f):
            yield {k:parse(k,v) for k,v in row.items()}


def parse(key,value):
    if key in {"case","offer","unit"}:
        return value
    if "|" in value:
        return [int(x) for x in value.split("|")]
    return float(value) if "." in value else int(value)


def markets(offers):
    for x in offers:
        u,e,fee=(x[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=x["offer"],unit=x["unit"],eligible_us_accounts=u,eligible_global_accounts=u+e,
                   us_annual_tam=u*fee,global_annual_tam=round(fee*(u+e*x["export_price_fraction"])))


def commercial(offers):
    for p in offers:
        first=p["opening_year"]
        off=first-START
        term=dict(first_year=first,operating_years=TEN,discount_rate=RATE,working_capital_fraction_of_revenue=.105)
        for label,branch,churn,price,cost,conv,manual in SCENARIOS:
            plan=p[f"{branch}_us"][off:]
            plan += [round(plan[-1]*1.075**k) for k in range(1,off+1)]
            offer={**p,"central_us_new":plan,"fixed_opex_annual_growth":.026}
            case=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conv)
            us,exp=plan_account_sales(offer,case,TEN)
            if manual:
                factor=1-p["robot_dependent_new_account_fraction"]
                for year in range(max(0,2033-first),TEN):
                    us[year],exp[year]=round(us[year]*factor),round(exp[year]*factor)
            for r in simulate(term,offer,case,us,exp):
                yield {"case":label,"offer":p["offer"],**r}


def programme(scenarios):
    for x in scenarios:
        first=x["first_service"]
        prior_installs=running=pv=peak=0
        for y in range(START,first+TEN):
            duration=max(0,y-first+1)
            ramp=min(1,duration/(2035-first+1))
            projects,cracks=(round(x[k]*ramp) for k in ("total_independent_projects","case_window_initial"))
            installed=round(x["installed_target"]*ramp)
            new_installs=installed-prior_installs
            previous=prior_installs
            prior_installs=installed
            onset=x["post_seal_start_for_second_cycle"]
            repeating=x["repeat_original_cases"] if onset and y>=onset else 0
            structural=x["expected_independent_qualified_structure_programmes"] if y>=2033 else 0
            growth=x["expected_independent_qualified_regrowth_programmes"] if y>=2033 else 0
            prep=round(x["prep_capex"]/(first-START)) if y<first else 0
            equipment=new_installs*x["price_per_installed_demonstrator"]+previous*x["price_per_installed_demonstrator"]*.06
            other=(projects*x["each_field_site_year"]+cracks*x["each_original_crack"]+repeating*x["each_repeat_observation"]
                   +structural*x["each_authority_structural_programme"]+growth*x["each_long_term_growth_programme"])
            direct=round((equipment+other)*(1-(.075 if y>=x["robot_available"] else 0)))
            cost=x["fixed_annual"]+prep+direct
            award=round(cost*x["sponsor_fraction"])
            residual=cost-award
            running-=residual
            peak=max(peak,-running)
            pv-=residual/(1+RATE)**(y-START)
            yield dict(case=x["case"],year=y,service_year=duration,installed_project_target=installed,
                       independent_field_projects_continuing_audit=projects,original_cracks_target=cracks,
                       linked_repeat_observations_target=repeating,
                       structural_programmes_funded_target=structural,volume_regrowth_programmes_funded_target=growth,
                       numeric_adoption_scope_50_if_accepted=installed>=50 and x["markets"]>=3 and x["buyers"]>=10,
                       second_deadline_possible_with_full_90_day_period_and_one_year=bool(repeating and onset<=2035),
                       independent_scope_and_field_cost=direct,preparation_capex=prep,total_cost=cost,
                       assumed_partner_funding=award,uncovered=residual,discounted_cash_after_partner=round(pv),
                       peak_residual_funding=peak)


def main():
    offers=list(load("offers.csv"))
    portfolio=list(programme(load("programme.csv")))
    cash=list(commercial(offers))
    outputs=dict(original_forecast=list(engineering.approved_forecast()),leakage_geometry=list(engineering.hydraulic_scale()),
                 engineering_recovery=list(engineering.mechanical_recovery()),sampling=list(engineering.independent_wilson_sensitivity()),
                 material_balance=list(engineering.material_balance()),avoided_maintenance=list(engineering.avoided_maintenance()),
                 commercial_markets=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[r for r in cash if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in cash if r["operating_year"]==TEN],funded_programme=portfolio,
                 funded_2035_2036=[r for r in portfolio if r["year"] in (2035,2036)],
                 funded_year_10=[r for r in portfolio if r["service_year"]==TEN])
    for name,rows in outputs.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
