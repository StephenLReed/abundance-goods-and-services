"""Replay contracted near-shore oversight, adjacent offers and original forecast."""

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


def program(cases):
    for p in cases:
        cumulative = pv = peak = prior_sites = prior_wc = 0
        for year in range(START,p["opening"]+YEARS):
            age = max(0,year-p["opening"]+1)
            ramp = RAMP[age-1] if age else 0
            sites = round(p["sites"]*ramp)
            operators = min(sites//2,p["independent_operators"])
            scheduled = sites*p["paid_hours_per_site"]
            flown = round(scheduled*p["safe_launch_fraction"])
            admission = sites*p["per_site_readiness"]
            hours_cash = flown*p["fee_per_actual_paid_hour"]
            revenue = admission+hours_cash
            prep = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            robotic = .91 if year>=p["qualified_robotics_year"] else 1
            cap = round((max(0,sites-prior_sites)+.085*prior_sites)*p["installation_cash"]*robotic)
            field_ops = round((flown+.22*(scheduled-flown))*p["hourly_supervised_cost"])
            device = sites*p["equipment_and_maintenance_per_site"]
            aid = sites*p["aid_extension_cost_per_site"]
            office = round(p["overhead"]*(.35+.65*ramp)) if age else 0
            total = prep+cap+field_ops+device+aid+office
            wc = round(revenue*.08)
            free = revenue-total-(wc-prior_wc)
            cumulative += free
            pv += free/(1+RATE)**(year-START)
            peak = max(peak,-cumulative)
            prior_sites,prior_wc=sites,wc
            point = p["expected_capped_baseline_ack"]-p["expected_capped_drone_ack"]
            ratio = point/p["expected_capped_baseline_ack"]
            pairs = operators*2*p["planned_pairs_per_operator_period"] if year==TARGET else 0
            yield dict(case=p["case"],year=year,operating_year=age,sites=sites,possible_independent_operators=operators,
                       scheduled_site_hours=scheduled,paid_flown_hours=flown,original_positive_pairs_planned=pairs,
                       comparator_capped_median_target=p["expected_capped_baseline_ack"],drone_capped_median_target=p["expected_capped_drone_ack"],
                       seconds_of_modeled_improvement=point,relative_modeled_improvement=round(ratio,6),
                       lower_bound_planning_target=p["expected_lower_gain_seconds"],
                       handoff_numeric_targets=bool(year==TARGET and sites>=4 and operators>=2 and p["qualified_parent_scope"]
                           and p["planned_pairs_per_operator_period"]>=50 and p["safe_launch_fraction"]>=.9
                           and point>=15 and ratio>=.2 and p["expected_lower_gain_seconds"]>0),
                       readiness_revenue=admission,flight_support_revenue=hours_cash,revenue=revenue,validation_startup=prep,
                       aircraft_site_and_replacement_cash=cap,staffed_supervision=field_ops,maintained_equipment=device,
                       optional_aid_coverage=aid,overhead=office,expense=total,working_cash=wc,cash_flow=free,
                       cumulative_cash=cumulative,discounted_cash=round(pv),capital_required=peak)


def direct_tam():
    domestic,external,annual = 620,1700,142000
    yield dict(offer="supervised_paired_near_shore_handoff",domestic_sites=domestic,global_sites=domestic+external,
               annual_us=domestic*annual,annual_global=round((domestic+external*.81)*annual))


def approved_outcome():
    for case,parent,exact,aid,independent,alt in (
        ("low",.5618,.123596,.01977536,.0705,.77123552),
        ("central",.8344,.383824,.14201488,.303856,.54223488),
        ("high",.9701,.756678,.49940748,.646662,.21412336)
    ):
        yield dict(approved_case=case,e193_patrol=parent,qualified_handoff=exact,qualified_handoff_and_earlier_aid=aid,
                   qualified_independent_detection=independent,ordered_lifeguard_and_fixed_view=alt)


def main():
    offers = load("offers.csv")
    sites = list(program(load("deployment.csv")))
    sales = list(commercial(offers))
    output = dict(offer_markets=list(market(offers)),direct_tam=list(direct_tam()),programme_cash=sites,
                  programme_2036=[r for r in sites if r["year"]==TARGET],
                  programme_year_10=[r for r in sites if r["operating_year"]==YEARS],
                  commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  capped_delay_sensitivity=list(engineering.censored_delays()),
                  false_notice_load=list(engineering.false_notice_workload()),approved_forecast=list(approved_outcome()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
