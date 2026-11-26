"""Cost equine field adoption and the separate original-pair evidence programme."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START,TARGET,YEARS=2027,2036,10
RATE=.12
CASES=(
    ("base","base",.15,.94,1.09,1,False),("central","central",.105,1,1,1,False),
    ("adjacent_uptake_high","high",.08,1,.97,1,False),("central_weak_demand","central",.17,.9,1.16,.61,False),
    ("central_delay_physical_automation","central",.105,1,1.055,1,True),
    ("adjacent_high_delay_physical_automation","high",.08,1,1.05,1,True),
)


def load(filename):
    with (HERE/filename).open(newline="") as f:
        for row in DictReader(f):
            yield {key:decode(key,value) for key,value in row.items()}


def decode(key,value):
    if key in {"case","offer","unit"}:
        return value
    if "|" in value:
        return [int(n) for n in value.split("|")]
    return float(value) if "." in value else int(value)


def markets(offers):
    for o in offers:
        u,x,fee=(o[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=o["offer"],unit=o["unit"],us_accounts=u,global_accounts=u+x,us_tam=u*fee,
                   global_tam=round(fee*(u+x*o["export_price_fraction"])))


def commercial(offers):
    for o in offers:
        first=o["opening_year"]
        term=dict(first_year=first,operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.075)
        offset=first-START
        for name,branch,churn,price,cost,demand,manual in CASES:
            schedule=o[f"{branch}_us"][offset:]
            schedule += [round(schedule[-1]*1.08**n) for n in range(1,offset+1)]
            offer={**o,"central_us_new":schedule,"fixed_opex_annual_growth":.025}
            case=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=demand)
            us,x=plan_account_sales(offer,case,YEARS)
            if manual:
                fraction=1-o["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-first),YEARS):
                    us[i],x[i]=round(us[i]*fraction),round(x[i]*fraction)
            for r in simulate(term,offer,case,us,x):
                yield {"offer":o["offer"],"case":name,**r}


def approved_programmes(settings):
    for p in settings:
        first=p["first_service"]
        prev_originals=pv=remaining=peak=0
        for year in range(START,first+YEARS):
            operating=max(0,year-first+1)
            progress=min(1,operating/(TARGET-first+1))
            sites,originals,pairs,seasons,successors,retired,days=(round(p[k]*progress) for k in (
                "sites","original_pairs_to_audit","pair_followup_cases","prior_seasons_to_verify","successor_horses",
                "retirement_cases","ordinary_final_workdays_target"))
            targets=[p[k] if year==TARGET else 0 for k in ("original_pair_pass","second_adult_generation_pass",
                                                           "strict_career_pass","optional_population_pass_targets")]
            maximum=p["credible_stock_ceiling"]
            assert not targets[3] or (maximum>=0 and targets[3]<=maximum*originals)
            evidence_bill=(originals-prev_originals+.08*prev_originals)*p["original_file_unit_cost"]+seasons*760
            annual_case_bill=pairs*p["followup_per_pair"]+retired*p["retirement_per_case"]
            successor_new=round(successors*.30)*p["successor_per_case"]
            variable_cost=round((evidence_bill+annual_case_bill+successor_new)*(1-(.06 if year>=p["robotics_ready"] else 0)))
            overhead=p["annual_overhead"]+sites*p["cost_per_site"]
            development=round(p["prelaunch_development"]/(first-START)) if year<first else 0
            gross=variable_cost+overhead+development
            partner=round(gross*p["partner_fraction"])
            gap=gross-partner
            remaining-=gap
            peak=max(peak,-remaining)
            pv-=gap/(1+RATE)**(year-START)
            prev_originals=originals
            yield dict(case=p["case"],year=year,operating_year=operating,delivery_sites=sites,
                       audited_original_pair_record_target=originals,pair_followup_target=pairs,
                       documented_historical_season_files_target=seasons,successor_horses_in_supported_stock=successors,
                       retired_horses_covered=retired,approved_workdays_target_on_successor_path=days,
                       same_pair_target=targets[0],two_generation_target=targets[1],same_pair_30_seasons_target=targets[2],
                       original_pairs_with_30_seasons_target=targets[3],original_pair_upper_bound_assumption=maximum if maximum>=0 else "",
                       funded_evidence_and_care=variable_cost,site_and_administration_cost=overhead,
                       preparation_spend=development,total_budget=gross,assumed_partner_funding=partner,unallocated=gap,
                       real_discounted_cash_after_partner=round(pv),peak_residual_funding=peak)


def main():
    offers=list(load("offers.csv"))
    annual=list(commercial(offers))
    programmes=list(approved_programmes(load("programme.csv")))
    outputs=dict(approved_forecast=list(engineering.forecast()),historical_risk_sensitivity=list(engineering.survival()),
                 cohort_limits=list(engineering.cohort_thresholds()),independent_tail_candidates=list(engineering.candidates()),
                 retirement_reserve=list(engineering.retirement()),market=list(markets(offers)),commercial_cash=annual,
                 commercial_2036=[r for r in annual if r["calendar_year"]==TARGET],
                 commercial_year_ten=[r for r in annual if r["operating_year"]==10],programme_cash=programmes,
                 programme_2036=[r for r in programmes if r["year"]==TARGET],
                 programme_year_ten=[r for r in programmes if r["operating_year"]==10])
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
