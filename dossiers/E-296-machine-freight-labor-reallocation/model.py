"""Replay contracted corridor fleet cash and separately priced freight assurance."""

from csv import DictReader
from math import ceil, exp, sqrt
from statistics import NormalDist
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START, TARGET, YEARS, RATE = 2027, 2036, 10, .12
RAMP = (.008,.017,.034,.075,.14,.24,.46,.73,1.,1.12)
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


def cash_and_operations(cases):
    z = NormalDist().inv_cdf(.95)
    for p in cases:
        prior_tractors = prior_ad = prior_sites = prior_net_lost_hours = prior_wc = 0
        cum = pv = peak = 0
        opening = p["opening"]
        for year in range(START, opening+YEARS):
            age = max(0, year-opening+1)
            ramp = RAMP[age-1] if age else 0
            tractors = round(p["tractor_target_2036"]*ramp)
            equipped = round(tractors*p["driverless_target_in_service"])
            conventional = tractors-equipped
            prev_conventional = prior_tractors-prior_ad
            purchases = max(0,conventional-prev_conventional) + round(prev_conventional*p["vehicle_annual_turnover"])
            purchases_ad = max(0,equipped-prior_ad) + round(prior_ad*p["vehicle_annual_turnover"])
            sites = ceil(tractors/p["tractors_per_site"])
            average_in_service = (tractors+prior_tractors)/2
            utilization = min(1,.49+.085*age)
            paid_loaded_miles = round(average_in_service*p["loaded_miles_per_tractor"]*utilization)
            programmed_driverless_frequency = p["driverless_share_2036"]*min(1,max(0,age-1)/7)
            driverless = round(paid_loaded_miles*programmed_driverless_frequency)
            all_miles = round(paid_loaded_miles/p["loaded_share"])
            driverless_all_miles = round(driverless/p["loaded_share"])
            baseline = p["baseline_driver_hours_per_loaded_mile"]*paid_loaded_miles
            lost_hours = driverless*(p["baseline_driver_hours_per_loaded_mile"]
                                    - p["reposition_hours_per_driverless_loaded_mile"])
            retained = baseline-lost_hours
            target_new_role_h = lost_hours*p["driverless_new_role_hours_over_lost"]
            incremental_lost_fte = max(0, lost_hours-prior_net_lost_hours)/1800
            original_workers = ceil(incremental_lost_fte/p["average_displaced_fte_per_worker"])
            incremental_roles = incremental_lost_fte*p["driverless_new_role_hours_over_lost"]
            qualified = int(incremental_roles*p["affected_workers_share_of_jobs"]*p["retention"]*p["pay_qualifies"])
            recovery = qualified/original_workers if original_workers else 0
            match_miles = round(driverless*p["comparator_exposure_fraction"])
            base_events = match_miles*p["serious_comparator_per_million"]/1e6
            treated_events = driverless*p["serious_comparator_per_million"]/1e6
            upper = exp(z*sqrt(p["assumed_safety_design_effect"]*(1/base_events + 1/treated_events))) if base_events>=5 else None
            physical_factor = .94 if year>=p["late_physical_automation_year"] else 1
            fleet_capex = round(physical_factor*(purchases*p["conventional_unit"]+purchases_ad*p["driverless_unit"]))
            site_capex = max(0,sites-prior_sites)*p["terminal_per_site"]
            earnings = round(paid_loaded_miles*p["paid_loaded_price"])
            staff_driver = round(retained*p["ordinary_labor_hour"])
            staff_tech = round(target_new_role_h*p["technical_labor_hour"])
            retrain = original_workers*p["training_cost_per_affected"]
            roadway = round(all_miles*(p["energy_per_total_mile"]+p["service_per_total_mile"]
                                       + p["liability_per_total_mile"])
                            + driverless_all_miles*p["driverless_increment_per_driverless_mile"])
            fixed = round(p["annual_core_at_full_scope"]*(.15+.85*ramp)) if age else 0
            operating = staff_driver+staff_tech+retrain+roadway+fixed
            wc = round(.075*earnings)
            change_wc = wc-prior_wc
            startup = p["initial_investment"] if year==START else 0
            cash_flow = earnings-operating-fleet_capex-site_capex-change_wc-startup
            cum += cash_flow
            pv += cash_flow/(1+RATE)**(year-START)
            peak = max(peak,-cum)
            yield dict(case=p["case"],year=year,operating_year=age,tractors_end=tractors,driverless_tractors_end=equipped,
                       terminals_end=sites,paid_loaded_miles=paid_loaded_miles,driverless_laden_miles=driverless,
                       on_road_total_miles=all_miles,modeled_loaded_ton_miles=paid_loaded_miles*17,
                       driver_hours_counterfactual=round(baseline),driver_hours_retained=round(retained),
                       reduction_fraction=round(lost_hours/baseline,5) if baseline else 0,
                       lost_driver_fte_equivalent=round(lost_hours/1800),new_technical_fte_equivalent=round(target_new_role_h/1800),
                       original_newly_affected_workers=original_workers,qualified_placements_with_followup_target=qualified,
                       qualified_placement_fraction_target=round(recovery,5),
                       comparable_serious_events_expected=round(base_events,3),
                       equal_rate_safety_upper95_planning=round(upper,5) if upper else "",
                       revenue=earnings,driver_cash=staff_driver,remote_and_field_cash=staff_tech,
                       transition_support_cash=retrain,energy_service_and_cover=roadway,core_opex=fixed,opex=operating,
                       fleet_capex=fleet_capex,terminal_capex=site_capex,working_cash_increase=change_wc,startup=startup,
                       free_cash_flow=cash_flow,operating_cash_per_total_mile=round(operating/all_miles,5) if all_miles else "",
                       cumulative_cash=cum,peak_cash_required=peak,discounted_cash=round(pv))
            prior_tractors,prior_ad,prior_sites,prior_net_lost_hours,prior_wc=(tractors,equipped,sites,lost_hours,wc)


def launch_market():
    for region, tractors, annual_loaded, price in (
        ("us_intercity_suitable",600000,85000,3.08),("external_compatible_networks",270000,80000,2.82)
    ):
        yield dict(region=region,assumed_addressable_tractors=tractors,assumed_annual_loaded_miles_per_tractor=annual_loaded,
                   modeled_loaded_market_miles=tractors*annual_loaded,annual_loaded_price=price,
                   freight_revenue_tam=round(tractors*annual_loaded*price))


def approved_outcome():
    for case,scale,hours,workers,alternative in (
        ("low",.38,.1368,.039672,.84508864),("central",.65,.3705,.181545,.7202404),
        ("high",.88,.6864,.494208,.44509696)
    ):
        yield dict(approved_case=case,commercial_scale=scale,material_hour_substitution=hours,
                   durably_paid_transfer=workers,ordered_mixed=alternative)


def main():
    offers = load("offers.csv")
    ops = list(cash_and_operations(load("fleet.csv")))
    sales = list(commercial(offers))
    output = dict(markets=list(market(offers)),fleet_tam=list(launch_market()),freight_cash=ops,
                  freight_2036=[r for r in ops if r["year"]==TARGET],
                  freight_year_10=[r for r in ops if r["operating_year"]==YEARS],commercial_cash=sales,
                  commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  crash_precision=list(engineering.collision_precision()),worker_sensitivity=list(engineering.transition_capacity()),
                  loaded_hour_sensitivity=list(engineering.freight_takeover()),approved_forecast=list(approved_outcome()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
