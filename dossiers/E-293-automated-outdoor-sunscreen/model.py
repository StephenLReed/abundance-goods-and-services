"""Replay outdoor placement delivery with separate material validation and hardware support."""

from csv import DictReader
from math import sqrt
from statistics import NormalDist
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
    if key in {"case","offer"}:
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


def programme(cases):
    z = NormalDist().inv_cdf(.95)
    for p in cases:
        cumulative = pv = peak = old_sites = old_wc = 0
        for year in range(START,p["opening"]+YEARS):
            age = max(0,year-p["opening"]+1)
            ramp = RAMP[age-1] if age else 0
            sites = round(p["site_target"]*ramp)
            ops = min(sites//2,p["operator_target"])
            attempts = sites*p["original_opportunities_per_site"]
            accepted = round(attempts*p["per_original_safely_accepted"])
            revenue = round(sites*p["annual_site_readiness"]+accepted*p["fee_per_accepted"])
            prep = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            leased_or_bought = max(0,sites-old_sites)+.07*old_sites
            automation = .9 if year>=p["qualified_robotics_year"] else 1
            cap = round(leased_or_bought*p["install_cost_per_site"]*automation)
            service = round(attempts*p["staff_and_cleaning_per_attempt"])
            supplies = round(attempts*p["consumables_per_attempt"])
            calibrate = sites*p["maintenance_and_calibration_per_site"]
            overhead = round(p["overhead"]*(.35+.65*ramp)) if age else 0
            total = prep+cap+service+supplies+calibrate+overhead
            wc = round(revenue*.075)
            free = revenue-total-(wc-old_wc)
            cumulative += free
            pv += free/(1+RATE)**(year-START)
            peak = max(peak,-cumulative)
            old_sites,old_wc=sites,wc
            lower = p["coverage_difference"]-z*p["paired_sd"]*sqrt(p["variance_multiplier"]/p["paired_n"])
            clinical_planning_gate = bool(year==TARGET and ops>=2 and p["per_original_safely_accepted"]>=.90
                                          and p["time_inclusive_median"]<=120 and p["calibrated_mass_ratio"]>=.95
                                          and lower>=-.05 and p["validated_absolute_limits"])
            yield dict(case=p["case"],year=year,operating_year=age,sites=sites,assumed_independent_operators=ops,
                       original_sessions=attempts,modeled_safely_accepted=accepted,median_seconds=p["time_inclusive_median"],
                       lower95_coverage_difference_sensitivity=round(lower,6),real_mass_comparator_ratio_target=p["calibrated_mass_ratio"],
                       common_numeric_scope=clinical_planning_gate,
                       exact_rail_numeric_target=clinical_planning_gate and bool(p["exact_rail_scope"]),
                       receipts=revenue,setup_validation_cash=prep,station_install_and_replacement=cap,
                       staffed_application_and_cleaning=service,actual_consumable_inputs=supplies,
                       maintenance_calibration=calibrate,opex=overhead,total_outlay=total,end_working_cash=wc,
                       free_cash=free,cumulative_cash=cumulative,discounted_cash=round(pv),peak_cash_needed=peak)


def site_market():
    us,external,price=920,2600,48000
    yield dict(mode="approved_outdoor_placement_site_year",domestic_sites=us,global_sites=us+external,
               annual_us_tam=us*price,annual_global_tam=round((us+.81*external)*price))


def approved():
    for tag,parent,main,any_device,other in (
        ("low",.1075,.016125,.3112875,.87564875),
        ("central",.2828,.093324,.52852848,.80694164),
        ("high",.6503,.416192,.87740032,.51958912)
    ):
        yield dict(approved_case=tag,rail_operation=parent,verified_exact_real_application=main,
                   qualified_any_device=any_device,ordered_human_or_assisted=other)


def main():
    offers = load("offers.csv")
    data = list(programme(load("deployment.csv")))
    sales = list(commercial(offers))
    output = dict(offer_markets=list(market(offers)),site_market=list(site_market()),programme_cash=data,
                  programme_2036=[r for r in data if r["year"]==TARGET],
                  programme_year_10=[r for r in data if r["operating_year"]==YEARS],
                  commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  calibration_arithmetic=list(engineering.lab_calibration()),placement_precision=list(engineering.placement_inference()),
                  original_duration_sensitivity=list(engineering.duration()),approved_forecast=list(approved()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
