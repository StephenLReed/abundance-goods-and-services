"""Replay climate-specific outdoor service and independent measurement contracts."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START, TARGET, YEARS, RATE = 2027, 2036, 10, .12
RAMP = (.016,.042,.085,.14,.26,.45,.75,1.,1.025,1.05)
HIGH_COMMISSION = (.018,.055,.11,.185,.32,.57,1.,1.,1.025,1.05)
CASES = (("base","base",.16,.92,1.11,1,False),("central","central",.115,1,1,1,False),
         ("adjacent_high","high",.09,1,.97,1,False),("slow_buyers","central",.16,.94,1.11,.65,False),
         ("central_late_robotics","central",.115,1,1.04,1,True),
         ("adjacent_high_late_robotics","high",.09,1,1.03,1,True))


def read(key,raw):
    if key in {"case","offer","market"}:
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


def heat_service(rows):
    for p in rows:
        cum=pv=peak=old_sites=old_wc=0
        commissioning = (RAMP if p["case"] in {"base_fixed_and_refuge","central_automatic_and_mist"}
                         else HIGH_COMMISSION)
        for year in range(START,p["opening"]+YEARS):
            age=max(0,year-p["opening"]+1)
            ramp=commissioning[age-1] if age else 0
            sites=round(ramp*p["target_sites"])
            scheduled=sites*p["hours_per_site"]
            realized=(1+p["opened_only_relative_gain"])*(1-p["original_closed_share"])-1
            oc_minutes=round(scheduled*p["baseline_minutes_per_scheduled_hour"]*(1+realized))
            water=scheduled*(1-p["original_closed_share"])*p["open_water_l_h"]/1000
            kwh=scheduled*(1-p["original_closed_share"])*p["cooled_surface_m2"]*p["thermal_w_m2"]/1000/p["cop"]
            setup=round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            cap=round((max(0,sites-old_sites)+.045*old_sites)*p["site_build"]*(.93 if year>=p["qualified_robotics"] else 1))
            field=sites*p["site_service_cash"]
            utilities=round(water*p["site_water_cost_per_m3"]+kwh*p["electric_price"])
            central=round(p["prep"]*.17*(.4+.6*ramp)) if age else 0
            receipts=sites*(p["readiness_fee"]+p["private_sponsor_per_site"])
            outlay=setup+cap+field+utilities+central
            wc=round(receipts*.065)
            free=receipts-outlay-(wc-old_wc)
            cum+=free
            pv+=free/(1+RATE)**(year-START)
            peak=max(peak,-cum)
            old_sites,old_wc=sites,wc
            shade=bool(p["automatic_shade"] and p["shade_area"]>=.8 and p["shade_utci"]>=3)
            mist=shade and p["mist_utci"]>=1 and p["mist_dry_bulb"]>=1
            all_components=(mist and p["pavement_surface_gain"]>=4 and p["pavement_mrt_gain"]>=1
                            and p["pavement_utci_p90_upper"]<=.5)
            service=(sites>=3 and p["combined_utci"]-p["utci_lower_margin"]>=4
                    and realized-p["use_lower_margin"]>=.20 and p["access_p90_upper"]<=.5
                    and p["baseline_minutes_per_scheduled_hour"]>=10)
            actual=service and all_components
            reach=engineering.lower_wilson(min(1,sites*p["assumed_qualified_fraction"]/p["original_candidate_sites"]),
                                          p["reach_sample_effective"])
            yield dict(case=p["case"],market=p["market"],year=year,operating_year=age,site_positions=sites,
                       original_hours=scheduled,expected_original_outdoor_visitor_minutes=oc_minutes,
                       use_gain_over_original=round(realized,6),use_gain_lower_assumption=round(realized-p["use_lower_margin"],6),
                       combined_utci_decrease_lower_assumption=round(p["combined_utci"]-p["utci_lower_margin"],6),
                       incremental_mist_c=p["mist_utci"],pavement_delta_mrt=p["pavement_mrt_gain"],
                       attached_water_m3=round(water,3),direct_surface_electric_kwh=round(kwh,3),
                       shade_point_target=bool(sites>=3 and shade),operating_integration_numeric_target=actual,
                       fixed_alternative_numeric_target=service and not p["automatic_shade"] and p["shade_area"]>=.8,
                       wider_reach_lower_planning=round(reach,6),wider_target=actual and reach>=.25,
                       severe_weather_day_floor_target_in_each_site_year=p["qualifying_severe_days_lowest_site_year"],
                       receipts=receipts,prequalification=setup,equipment_and_civil_capital=cap,
                       personnel_and_maintenance=field,direct_utilities=utilities,central_assurance=central,total_outlay=outlay,
                       working_cash=wc,free_cash=free,cumulative_cash=cum,discounted_cash=round(pv),peak_capital=peak)


def aggregate(rows):
    for case in sorted({r["case"] for r in rows}):
        for year in range(START,2039):
            cur=[r for r in rows if r["case"]==case and r["year"]==year]
            yield dict(case=case,year=year,operating_year=max(0,year-2028),site_positions=sum(r["site_positions"] for r in cur),
                       two_market_numeric_target=all(r["operating_integration_numeric_target"] for r in cur),
                       fixed_alternative_both_markets=all(r["fixed_alternative_numeric_target"] for r in cur),
                       wider_both_markets=all(r["wider_target"] for r in cur),
                       additional_severe_site_day_target_only=all(r["severe_weather_day_floor_target_in_each_site_year"]>=10 for r in cur),
                       planned_annual_water_m3=round(sum(r["attached_water_m3"] for r in cur)),
                       modeled_original_visitor_hours=round(sum(r["expected_original_outdoor_visitor_minutes"] for r in cur)/60),
                       revenue=sum(r["receipts"] for r in cur),total_outlay=sum(r["total_outlay"] for r in cur),
                       free_cash=sum(r["free_cash"] for r in cur),discounted_cash=sum(r["discounted_cash"] for r in cur),
                       separately_financed_peak_sum=sum(r["peak_capital"] for r in cur))


def direct_market():
    for tag,us,ex,fee in (
        ("site_contract_and_sponsorship",12800,32000,73500),("standalone_private_shade_and_refuge",18900,38600,37000)
    ):
        yield dict(offer=tag,assumed_us_sites=us,assumed_global_sites=us+ex,annual_US_TAM=us*fee,
                   annual_global_TAM=round((us+.79*ex)*fee))


def forecast():
    for tag,shade,mist,components,repeat,reach,severe,fixed,absence in (
        ("low",.852,.31548,.18164,.08933,.0305,.01805,.74358,.99933),
        ("central",.95795,.58752,.43987,.31014,.16562,.10346,.62113,.99712),
        ("high",.99052,.83327,.75603,.65513,.48910,.39846,.32826,.98152),
    ):
        yield dict(case=tag,shade=shade,mist=mist,three_components=components,actual_joint_use=repeat,
                   broader_reach=reach,severe_scope=severe,fixed_shade_ordered=fixed,no_regional_weather_control_verified=absence)


def main():
    offers=load("offers.csv")
    op=list(heat_service(load("sites.csv")))
    combined=list(aggregate(op))
    sales=list(commercial(offers))
    result=dict(offer_markets=list(market(offers)),direct_markets=list(direct_market()),
                programme_cash=op,programme_2036=[r for r in op if r["year"]==TARGET],
                combined_cash=combined,combined_2036=[r for r in combined if r["year"]==TARGET],
                combined_year_10=[r for r in combined if r["operating_year"]==YEARS],
                commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                water_headroom=list(engineering.mist_budget()),pavement_energy=list(engineering.surface_load()),
                original_occupancy=list(engineering.original_occupancy()),approved_forecast=list(forecast()))
    for filename,rows in result.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
