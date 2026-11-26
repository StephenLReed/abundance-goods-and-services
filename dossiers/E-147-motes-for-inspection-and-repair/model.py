"""Model inspection product economics and separate actual-qualification work."""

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
    ("base","base",.16,.94,1.11,1,False),("central","central",.11,1,1,1,False),
    ("adjacent_high","high",.08,1,.97,1,False),("central_slow_payers","central",.18,.92,1.17,.62,False),
    ("central_late_robotics","central",.11,1,1.06,1,True),("high_late_robotics","high",.08,1,1.04,1,True),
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
    for offer in offers:
        u,x,fee=(offer[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=offer["offer"],unit=offer["unit"],eligible_us_accounts=u,eligible_global_accounts=u+x,
                   us_annual_tam=u*fee,global_annual_tam=round(fee*(u+x*offer["export_price_fraction"])))


def commercial(offers):
    for p in offers:
        first=p["opening_year"]
        offset=first-START
        term=dict(first_year=first,operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.10)
        for name,branch,churn,fee,cost,conv,manual in CASES:
            schedule=p[f"{branch}_us"][offset:]
            schedule += [round(schedule[-1]*1.07**year) for year in range(1,offset+1)]
            offer={**p,"central_us_new":schedule,"fixed_opex_annual_growth":.025}
            scenario=dict(churn=churn,price_multiplier=fee,cost_multiplier=cost,new_account_multiplier=conv)
            u,x=plan_account_sales(offer,scenario,YEARS)
            if manual:
                share=1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-first),YEARS):
                    u[i],x[i]=round(u[i]*share),round(x[i]*share)
            for result in simulate(term,offer,scenario,u,x):
                yield {"case":name,"offer":p["offer"],**result}


def programme(cases):
    for p in cases:
        first=p["first_service"]
        previous=pv=cumulative=peak=0
        for year in range(START,first+YEARS):
            elapsed=max(0,year-first+1)
            ramp=min(1,elapsed/(TARGET-first+1))
            property_p,machinery_p=(round(ramp*p[k]) for k in ("property_programmes","machinery_programmes"))
            active=property_p+machinery_p
            upgrade=max(0,active-previous)*p["capital_per_equipped_provider"]
            previous=active
            orders=p["scheduled_each"]*active
            repair=p["repair_cohorts"] if year>=2033 else 0
            wall=p["wall_fixture_cohorts"] if year>=2033 else 0
            strict_ready=bool(p["strict_body_genuine"] and p["earliest_valid_strict_deployment"]
                              and year>=p["earliest_valid_strict_deployment"] and property_p>=1 and machinery_p>=1)
            genuine=first<=year and p["case"]!="base_staff_and_probe_receipts"
            prep=round(p["preparation"]/(first-START)) if year<first else 0
            direct=upgrade+active*p["each_provider_annual"]+orders*p["each_original_inspection"]
            direct += repair*10*p["each_original_repair"]+wall*p["each_wall_acceptance_overhead"]
            earned=round(direct*(1-(.075 if year>=p["robot_available"] else 0)))
            cost=prep+earned+p["fixed_annual"]
            support=round(cost*p["partner_fraction"])
            gap=cost-support
            cumulative-=gap
            peak=max(peak,-cumulative)
            pv-=gap/(1+RATE)**(year-START)
            yield dict(case=p["case"],year=year,service_year=elapsed,property_programmes_target=property_p,
                       machinery_programmes_target=machinery_p,original_inspection_orders_target=orders,
                       minimum_core_opportunity_scope_if_accepted=genuine and property_p>=1 and machinery_p>=1,
                       strict_scope_target_if_motion_and_recovery_verified=strict_ready,
                       routine_and_wall_repair_cohorts_target=repair,separate_wall_fixture_cohorts=wall,
                       original_corrections_target=repair*10,
                       accepted_corrections_target=p["independent_retained_repairs_target"] if repair else 0,
                       autonomous_navigation_programmes_target=min(active,p["normal_navigation_cases"]),
                       prep_capex=prep,direct_service_and_acquisition=earned,total_cost=cost,partner_funding_needed=support,
                       uncovered=gap,real_discounted_after_partner=round(pv),peak_residual_funding=peak)


def main():
    offers=list(load("offers.csv"))
    paid=list(commercial(offers))
    programmes=list(programme(load("programme.csv")))
    outputs=dict(original_forecast=list(engineering.approved_forecast()),energy_and_work_time=list(engineering.energy_time()),
                 largest_envelope=list(engineering.qualified_envelope()),original_job_sensitivity=list(engineering.reliability()),
                 market=list(markets(offers)),commercial_cash=paid,commercial_2036=[r for r in paid if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in paid if r["operating_year"]==10],funded_work=programmes,
                 funded_2036=[r for r in programmes if r["year"]==TARGET],
                 funded_year_10=[r for r in programmes if r["service_year"]==10])
    for name,records in outputs.items():
        write_rows(HERE/"projections"/(name+".csv"),records)


if __name__=="__main__":
    main()
