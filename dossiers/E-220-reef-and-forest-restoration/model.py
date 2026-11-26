"""Replay service sales, original habitat cohorts and funded follow-up."""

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
    ("base","base",.15,.94,1.11,1,False),("central","central",.105,1,1,1,False),
    ("adjacent_high","high",.08,1,.97,1,False),("central_delayed_awards","central",.17,.91,1.17,.60,False),
    ("central_late_robotics","central",.105,1,1.055,1,True),("adjacent_late_robotics","high",.08,1,1.055,1,True),
)


def load(file):
    with (HERE/file).open(newline="") as f:
        for row in DictReader(f):
            yield {k:parse(k,v) for k,v in row.items()}


def parse(key,value):
    if key in {"case","offer","unit","pathway"}:
        return value
    if "|" in value:
        return [int(n) for n in value.split("|")]
    return float(value) if "." in value else int(value)


def markets(rows):
    for r in rows:
        u,x,fee=(r[k] for k in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=r["offer"],unit=r["unit"],eligible_us_accounts=u,eligible_global_accounts=u+x,
                   us_annual_tam=u*fee,global_annual_tam=round(fee*(u+x*r["export_price_fraction"])))


def commercial(offers):
    for x in offers:
        first=x["opening_year"]
        off=first-START
        term=dict(first_year=first,operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.095)
        for name,branch,churn,price,cost,conv,manual in CASES:
            schedule=x[f"{branch}_us"][off:]
            schedule += [round(schedule[-1]*1.07**n) for n in range(1,off+1)]
            offer={**x,"central_us_new":schedule,"fixed_opex_annual_growth":.025}
            setting=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conv)
            u,e=plan_account_sales(offer,setting,YEARS)
            if manual:
                remaining=1-x["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-first),YEARS):
                    u[i],e[i]=round(u[i]*remaining),round(e[i]*remaining)
            for result in simulate(term,offer,setting,u,e):
                yield {"offer":x["offer"],"case":name,**result}


def programme(cases):
    for x in cases:
        first=x["first_service"]
        begin=x["new_project_start_year"]
        pv=run=peak=0
        for year in range(START,first+YEARS):
            elapsed=max(0,year-first+1)
            cohort_age=max(0,year-begin)
            reef_area=x["reef_hectares"] if year>=begin else 0
            acres=x["forest_acres"] if year>=begin else 0
            historic_reef=x["verified_2026_historical_reef_hectare_target"]
            historic_forest=x["verified_2026_historical_forest_acres_target"]
            # Historic projects are distinct registered cohorts. Extra cost funds archival and current checks.
            historical_audit=int(year>=first)*(historic_reef*334000+historic_forest*284)
            contract_capital=round(x["capital_before_start"]/(first-START)) if year<first else 0
            reef_initial=reef_area*x["reef_initial_per_hectare"] if year==begin else 0
            forest_initial=acres*x["forest_initial_per_acre"] if year==begin else 0
            monitoring=0 if year<begin else x["reef_sites"]*x["reef_site_annual"]+acres*x["forest_acre_annual"]
            direct=round((reef_initial+forest_initial+monitoring+historical_audit)*(1-(.075 if year>=x["robot_start"] else 0)))
            cost=x["annual_fixed"]+direct+contract_capital
            fund=round(cost*x["sponsor_share"])
            gap=cost-fund
            run-=gap
            peak=max(peak,-run)
            pv-=gap/(1+RATE)**(year-START)
            reef_pass=(min(x["reef_y4_lb"],x["reef_y5_lb"])>=5 and min(x["reef_y4_func_lb"],x["reef_y5_func_lb"])>=.10
                       and reef_area>=1 and x["reef_sites"]>=3 and cohort_age>=5)
            relative_speed_ok=x["pathway"]=="stewardship" or min(x["forest_y4_rate_ratio_lb"],x["forest_y5_rate_ratio_lb"])>=.20
            forest_pass=(min(x["forest_y4_lb"],x["forest_y5_lb"])>=5 and min(x["forest_y4_function_lb"],x["forest_y5_function_lb"])>=.20
                         and relative_speed_ok
                         and acres>=1000 and x["forest_sites"]>=3 and cohort_age>=5)
            duration_hold=historic_reef>=1 and historic_forest>=1000 and year>=2036 and x["disturbance_record_gate"]
            yield dict(case=x["case"],pathway=x["pathway"],year=year,service_year=elapsed,new_cohort_elapsed_years=cohort_age,
                       reef_hectares_registered=reef_area,forest_acres_registered=acres,
                       qualifying_historical_reef_hectares_needed=historic_reef,
                       qualifying_historical_forest_acres_needed=historic_forest,
                       reef_year_four_min_cover_points_target=x["reef_y4_lb"],reef_year_five_min_cover_points_target=x["reef_y5_lb"],
                       programme_numeric_joint_five_year_target_clear=reef_pass and forest_pass,
                       historical_ten_year_evidence_target_met_if_documented=bool(duration_hold),
                       followup_funding_years_target=x["years_of_funded_followup"],direct_intervention_and_observation=direct,
                       predeployment_capex=contract_capital,total_budget=cost,partner_awards_needed=fund,unfunded=gap,
                       running_discounted_cash_after_partner=round(pv),peak_residual_funding=peak)


def main():
    offers=list(load("offers.csv"))
    cash=list(commercial(offers))
    plans=list(programme(load("programme.csv")))
    facts=dict(original_forecast=list(engineering.approved_forecasts()),reef_response=list(engineering.reef_stresses()),
               forest_rate_reference=list(engineering.forest_rates()),markets=list(markets(offers)),commercial_cash=cash,
               commercial_2036=[r for r in cash if r["calendar_year"]==TARGET],
               commercial_year_10=[r for r in cash if r["operating_year"]==10],funded_work=plans,
               funded_2036=[r for r in plans if r["year"]==TARGET],funded_year_10=[r for r in plans if r["service_year"]==10])
    for name,data in facts.items():
        write_rows(HERE/"projections"/(name+".csv"),data)


if __name__=="__main__":
    main()
