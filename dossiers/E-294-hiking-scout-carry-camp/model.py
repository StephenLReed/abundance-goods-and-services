"""Replay incremental trail scouting service and separately marketed assurance."""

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


def incremental_programme(cases):
    for p in cases:
        cum = pv = peak = prior_sites = prior_wc = 0
        for year in range(START,p["opening"]+YEARS):
            age = max(0,year-p["opening"]+1)
            ramp = RAMP[age-1] if age else 0
            sites = round(p["sites_in_2036"]*ramp)
            operator_capacity = min(sites//2,p["site_operators"])
            original = sites*p["original_parent_trips_per_site"]
            joined_fraction = p["original_parent_pass"]*p["conditional_scout_acceptance"]*(1-p["scout_shared_outage"])
            joined = round(original*joined_fraction)
            # The narrower base and central can earn for delivered information even without full parent completion.
            paid_scout = round(original*p["conditional_scout_acceptance"]*(1-p["scout_shared_outage"]))
            hardware_unit = p["site_installation"]*(.9 if year>=p["qualified_robotics_year"] else 1)
            cap = round((max(0, sites-prior_sites)+.09*prior_sites)*hardware_unit)
            staff = round(original*p["attempt_cash"])
            maintain = sites*p["site_maintenance"]
            overhead = round(p["opex_at_scale"]*(.37+.63*ramp)) if age else 0
            prep = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            fees = sites*p["funded_readiness_per_site"]
            report_cash = paid_scout*p["accepted_scout_per_trip_cash"]
            revenue = fees+report_cash
            costs = cap+staff+maintain+overhead+prep
            wc = round(revenue*.08)
            cash = revenue-costs-(wc-prior_wc)
            cum += cash
            pv += cash/(1+RATE)**(year-START)
            peak = max(peak,-cum)
            prior_sites,prior_wc=sites,wc
            yield dict(case=p["case"],year=year,operating_year=age,site_count=sites,modeled_independent_operators=operator_capacity,original_parent_requests=original,
                       join_target=joined,origins_with_billable_route_reports=paid_scout,
                       joint_original_margin_sensitivity=round(joined_fraction,7),
                       meets_point_joint_and_site_margin=bool(p["operational_parent_scope"] and operator_capacity>=2 and joined_fraction>=.9),
                       incremental_site_fees=fees,incremental_report_revenue=report_cash,total_scout_revenue=revenue,
                       installation_replacement_cash=cap,run_and_supervise=staff,site_maintenance=maintain,
                       overhead=overhead,initial_validation=prep,incremental_outlay=costs,working_cash=wc,
                       free_cash=cash,cumulative_cash=cum,discounted_cash=round(pv),peak_capital=peak)


def programme_market():
    domestic,external,fee = 385,1260,93_000
    yield dict(mode="incremental_verified_scouting",us_sites=domestic,global_sites=domestic+external,
               us_annual_tam=domestic*fee,global_annual_tam=round((domestic+.82*external)*fee))


def approved():
    for case,parent,exact,alternative in (
        ("low",.02387168,.00477434,.92555987),
        ("central",.20412888,.08777542,.84836886),
        ("high",.62308008,.45484846,.50699093),
    ):
        yield dict(approved_case=case,e193_exact_parent=parent,conditional_scout_stage=round(exact/parent,6),
                   exact_joint=exact,ordered_guided=alternative)


def main():
    offers = load("offers.csv")
    sites = list(incremental_programme(load("deployment.csv")))
    sales = list(commercial(offers))
    output = dict(offer_markets=list(market(offers)),programme_markets=list(programme_market()),programme_cash=sites,
                  programme_2036=[r for r in sites if r["year"]==TARGET],
                  programme_year_10=[r for r in sites if r["operating_year"]==YEARS],
                  commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  joined_sensitivity=list(engineering.joined_reliability()),clock_sensitivity=list(engineering.route_clock()),
                  approved_forecast=list(approved()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
