"""Replay facilities by surface, retained human work and distinct audit contracts."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START, TARGET, YEARS, RATE = 2027, 2036, 10, .12
RAMP = (.016,.042,.085,.14,.26,.45,.75,1.,1.025,1.05)
CASES = (("base","base",.16,.92,1.11,1,False),("central","central",.115,1,1,1,False),
         ("adjacent_high","high",.09,1,.97,1,False),("slow_buyers","central",.16,.94,1.11,.65,False),
         ("central_late_robotics","central",.115,1,1.04,1,True),
         ("adjacent_high_late_robotics","high",.09,1,1.03,1,True))


def read(key,raw):
    if key in {"case","offer","family"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(file):
    with (HERE/file).open(newline="") as f:
        return [{k:read(k,v) for k,v in row.items()} for row in DictReader(f)]


def market(offers):
    for p in offers:
        us, ex, fee = p["us_buyers"], p["export_buyers"], p["annual_us_fee"]
        yield dict(offer=p["offer"],us_buyers=us,global_buyers=us+ex,us_tam=us*fee,
                   global_tam=round(fee*(us+ex*p["export_price_fraction"])))


def commercial(offers):
    for p in offers:
        term = dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,
                    working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in CASES:
            offer = {**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                     "fixed_opex_annual_growth":.025}
            case = dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us, ex = plan_account_sales(offer,case,YEARS)
            if late:
                share = 1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i] = round(us[i]*share),round(ex[i]*share)
            for result in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**result)


SURFACE_CASES = (
    ("base","base",1,1.10,2045,0,False),
    ("central","central",1,1,2035,0,False),
    ("depicted_high","high",1,1,2033,0,False),
    ("high_staffed_physical_support","high",1,1.16,2045,0,False),
    ("high_weather_and_access_pressure","high",.83,1.13,2035,.080,False),
    ("high_additional_verified_automation","high",.95,1.03,2033,0,True),
)


def facility_plans(surfaces):
    for p in surfaces:
        for name,branch,price,cost,robotics,weather,tighter in SURFACE_CASES:
            cum = pv = peak = prior_sites = prior_wc = 0
            for year in range(START,p["opening"]+YEARS):
                age = max(0,year-p["opening"]+1)
                ramp = RAMP[age-1] if age else 0
                sites = round(p[f"{branch}_sites"]*ramp)
                originals = sites*p["original_service_units_site"]
                scope = p[f"{branch}_ready_share"]*(1-weather)
                ready = round(originals*scope)
                powered = min(scope,p[f"{branch}_power_share"]*(1-weather))
                qualified_robots = year>=robotics
                autonomous = min(powered,p["high_unattended_share"]+(0.04 if tighter else 0)) if qualified_robots and branch=="high" else 0
                labor_hours_ratio = min(1,p["high_original_hours_share"]*(.63 if tighter else 1)) if qualified_robots and branch=="high" else 1
                labor_cost_ratio = min(1,p["high_orig_direct_cost_share"]*(.63 if tighter else 1)) if qualified_robots and branch=="high" else 1
                setup = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
                site_receipts = round(sites*p["annual_us_fee"]*price)
                expense_field = round(sites*p["annual_field_labor"]*cost*(.80 if tighter else 1))
                other_service = round(sites*(p["annual_energy_and_wear"]+p["annual_validation"])*cost)
                office = round(p["annual_core_at_scale"]*(.35+.65*ramp)) if age else 0
                physical = .91 if qualified_robots else 1
                installs = round((max(0,sites-prior_sites)+.061*prior_sites)*p["footprint_installation"]*physical*cost)
                expense = setup+expense_field+other_service+office+installs
                wc = round(.08*site_receipts)
                cash = site_receipts-expense-(wc-prior_wc)
                cum += cash
                pv += cash/(1+RATE)**(year-START)
                peak = max(peak,-cum)
                prior_sites,prior_wc=sites,wc
                yield dict(case=name,family=p["family"],year=year,operating_year=age,qualified_access_target=sites,
                           us_suitable_sites=p["us_suitable_sites"],site_scope_share=round(sites/p["us_suitable_sites"],5),
                           daily_and_seasonal_service_originals=originals,expected_ready_service=ready,
                           benchmark_accepted_share=round(scope,5),powered_original_weight_share=round(powered,5),
                           unattended_original_weight_share=round(autonomous,5),hours_ratio_vs_best=round(labor_hours_ratio,5),
                           direct_labor_cost_ratio_vs_best=round(labor_cost_ratio,5),
                           numeric_site_and_work_targets=sites>=20 and scope>=.9 and powered>=.5,
                           incremental_contract_receipts=site_receipts,state_and_staffed_support=expense_field,
                           energy_wear_and_site_validation=other_service,core_overhead=office,development_cash=setup,
                           install_and_replacement=installs,expense=expense,working_cash=wc,free_cash=cash,
                           cumulative_cash=cum,discounted_cash=round(pv),peak_cash=peak)


def combined(facilities):
    for case, *_ in SURFACE_CASES:
        running = peak = pv = 0
        for year in range(START,2029+YEARS):
            scope = [r for r in facilities if r["case"]==case and r["year"]==year]
            sites = sum(r["qualified_access_target"] for r in scope)
            revenue = sum(r["incremental_contract_receipts"] for r in scope)
            outlay = sum(r["expense"] for r in scope)
            free = sum(r["free_cash"] for r in scope)
            running += free
            peak = max(peak,-running)
            pv += free/(1+RATE)**(year-START)
            families = {r["family"] for r in scope if r["numeric_site_and_work_targets"]}
            seven = len(families)==7
            yield dict(case=case,year=year,operating_year=max(0,year-2028),total_contracted_sites=sites,
                       families_numeric_target_count=len(families),six_core_targets=len(families-{"grass"})==6,
                       seven_targets=seven,seven_with_national_coverage_targets=seven and all(r["site_scope_share"]>=.10 for r in scope),
                       seven_with_unattended_targets=seven and all(r["unattended_original_weight_share"]>=.90 for r in scope),
                       seven_with_large_labor_reduction_targets=seven and all(r["hours_ratio_vs_best"]<=.2
                           and r["direct_labor_cost_ratio_vs_best"]<=.2 for r in scope),
                       revenue=revenue,outlay=outlay,free_cash=free,total_cumulative_cash=running,
                       direct_discounted_cash=round(pv),peak_external_capital=peak)


def surface_market(rows):
    for p in rows:
        us, ex, fee = p["us_suitable_sites"],p["export_suitable_sites"],p["annual_us_fee"]
        yield dict(family=p["family"],assumed_us_sites=us,assumed_global_sites=us+ex,us_annual_tam=us*fee,
                   global_annual_tam=round((us+ex*p["annual_price_export_fraction"])*fee))


def approved_forecast():
    for tag,six,seven,reach,labor,automation,alternative in (
        ("low",.01880,.00717,.00108,.00050,.00072,.87369),
        ("central",.23399,.13912,.05426,.03061,.04730,.81783),
        ("high",.73437,.62035,.46526,.36600,.43424,.37396),
    ):
        yield dict(approved_case=tag,six_clay=six,full_seven=seven,expanded_reach=reach,
                   large_labor_reduction=labor,unattended=automation,ordered_focused=alternative)


def main():
    offers=load("offers.csv")
    surfaces=load("surfaces.csv")
    detail=list(facility_plans(surfaces))
    total=list(combined(detail))
    sales=list(commercial(offers))
    output = dict(offer_markets=list(market(offers)),surface_market=list(surface_market(surfaces)),
                  surface_cash=detail,surface_2036=[r for r in detail if r["year"]==TARGET],
                  combined_cash=total,combined_2036=[r for r in total if r["year"]==TARGET],
                  combined_year_10=[r for r in total if r["operating_year"]==YEARS],
                  commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  site_precision=list(engineering.site_precision()),labor_sensitivity=list(engineering.hidden_labor()),
                  duty_windows=list(engineering.original_loaded_windows()),approved_forecast=list(approved_forecast()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
