"""Replay recreational formation hardware and site economics, validation and independent contracts."""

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
RAMP = (.035,.070,.15,.28,.47,.69,1.,1.09,1.17,1.24)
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
        cum = pv = peak = prior_sites = prior_wc = 0
        for year in range(START,p["opening"]+YEARS):
            age = max(0,year-p["opening"]+1)
            ramp = RAMP[age-1] if age else 0
            sites = min(p["full_sites"], max(1,round(p["full_sites"]*ramp))) if year>=p["site_start_year"] else 0
            new_sites = max(0,sites-prior_sites)
            us = round(p["domestic_units"]*ramp) if year>=p["units_opening_year"] else 0
            ex = round(p["foreign_units"]*ramp) if year>=p["units_opening_year"]+1 else 0
            ex_cash = round(ex*p["hardware_unit_price"]*p["export_price_fraction"])
            hardware_revenue = us*p["hardware_unit_price"]+ex_cash
            site_revenue = sites*p["program_contract_fee"]
            qualified_robotics = year>=p["qualified_physical_automation_year"]
            manufacturing = round((us+ex)*p["hardware_preautomation_cost"]*(.87 if qualified_robotics else 1))
            support = (us+ex)*p["acquisition_and_support_per_unit"]+sites*p["site_direct_cost"]
            validation = round(p["annual_qualification_opex"]*(.45+.55*ramp)) if age else 0
            office = round(p["annual_rnd_at_scale"]*(.59+.41*ramp)) if age else 0
            capex = new_sites*p["activation_and_verify_site_cost"]
            cash = hardware_revenue+site_revenue
            wc = round(cash*p["working_capital_fraction"])
            change_wc = wc-prior_wc
            prep = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            expenses = manufacturing+support+validation+office+capex+prep
            free = cash-expenses-change_wc
            cum += free
            pv += free/(1+RATE)**(year-START)
            peak = max(peak,-cum)
            prior_wc,prior_sites = wc,sites
            original = round(p["original_eligible_sessions_by_2036"]*ramp) if year>=p["formation_allowed_year"] else 0
            flown = int(original*p["flown_fraction"])
            eligible = min(flown,int(original*p["original_duty_fraction"]))
            size = p["formation_size"]
            air = 1-p["transition_fraction"]
            group = (air*(size-1)/size*p["follower_savings"]-air/size*p["extra_lead_sink"]
                     -p["transition_fraction"]*p["extra_transition_sink"])
            se = p["paired_difference_sd"]*sqrt(p["dependence_multiplier"]/eligible) if eligible else None
            group_lower = group-z*se if se is not None else None
            follower_lower = p["follower_savings"]-z*se if se is not None else None
            yield dict(case=p["case"],year=year,operating_year=age,active_programs=sites,original_sessions_target=original,
                       flown_target=flown,completed_original_duty_target=eligible,
                       original_completion_share=round(eligible/original,6) if original else "",
                       modeled_follower_gain=round(p["follower_savings"],6),modeled_group_gain=round(group,6),
                       follower_lower95_sensitivity=round(follower_lower,6) if follower_lower is not None else "",
                       group_lower95_sensitivity=round(group_lower,6) if group_lower is not None else "",
                       target_numeric_margins=bool(original and sites>=2 and flown>=30 and eligible/original>=.9
                                                and p["follower_savings"]>=.1 and group>=.08 and min(group_lower,follower_lower)>0),
                       us_paid_units=us,export_paid_units=ex,hardware_revenue=hardware_revenue,site_contract_revenue=site_revenue,
                       revenue=cash,manufacturing_cost=manufacturing,direct_support=support,validation_cost=validation,
                       recurring_development_and_opex=office,field_deploy_capex=capex,initial_development=prep,
                       total_outlay=expenses,change_working_cash=change_wc,free_cash=free,total_cumulative_cash=cum,
                       discounted_cash=round(pv),peak_cash_required=peak)


def formation_market():
    for item,domestic,domestic_price,external,external_price in (
        ("compatible_new_or_retrofit_formation_package",170,17400,540,13746),
        ("independent_club_fleet_integration",26,19500,94,15600)
    ):
        yield dict(item=item,us_addressable=domestic,global_addressable=domestic+external,us_annual_addressable=domestic*domestic_price,
                   annual_global_addressable=domestic*domestic_price+external*external_price)


def original_forecast():
    for case,hold,main,pilot,alternative in (
        ("low",.0704,.016896,.04525312,.8847936),
        ("central",.2352,.096432,.16997904,.8132112),
        ("high",.6075,.42525,.5218425,.517275)
    ):
        yield dict(approved_case=case,qualified_hold_and_effect=hold,automatic_main=main,
                   union_including_pilot_initiated=pilot,ordered_manual_or_solo=alternative)


def main():
    offered = load("offers.csv")
    op = list(programme(load("deployment.csv")))
    sales = list(commercial(offered))
    output = dict(adjacent_markets=list(market(offered)),formation_markets=list(formation_market()),programme_cash=op,
                  programme_2036=[r for r in op if r["year"]==TARGET],
                  programme_year_10=[r for r in op if r["operating_year"]==YEARS],commercial_cash=sales,
                  commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  group_aerodynamics=list(engineering.group_performance()),
                  study_power=list(engineering.independent_comparisons()),
                  program_and_duty=list(engineering.cohort_attainment()),approved_forecast=list(original_forecast()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
