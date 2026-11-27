"""Project national monitoring capacity, public financing and separate services."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

YEAR_ZERO, OPENING, TARGET, YEARS, RATE = 2027, 2029, 2036, 10, .12
RAMP=(.14,.23,.36,.49,.64,.78,.92,1,1,1)
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","market","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(filename):
    with (HERE/filename).open(newline="") as file:
        return [{k:value(k,v) for k,v in row.items()} for row in DictReader(file)]


def institute(inputs):
    for row in inputs:
        last_lanes=previous_wc=cash=npv=gap=0
        for y in range(YEAR_ZERO,OPENING+YEARS):
            age=max(0,y-OPENING+1)
            scale=RAMP[age-1] if age else 0
            all_lanes=row["independent_lanes"]
            required=all_lanes*10
            elapsed_lanes=all_lanes*min(10,y-YEAR_ZERO+1)
            lane_process=min(required,elapsed_lanes,round(scale*row["annual_lane_capacity_2036"]))
            budgeted_verified=min(lane_process,round(required*row["coverage_target_share"]*scale))
            lanes=min(all_lanes,round(all_lanes*scale)) if age else 0
            reviewers=round(row["annual_assurance_hours"]*scale)
            automation=.92 if y>=row["robot_qualified_year"] else 1
            research=round(reviewers*row["loaded_review_hour"])
            fixed=round(row["annual_fixed_platform_cost"]*(.52+.48*scale)) if age else 0
            instruments=round(row["field_devices"]*(.66+.34*scale)*3500*automation) if age else 0
            connections=round((max(0,lanes-last_lanes)+lanes*.08)*row["capital_per_connected_lane"]*automation)
            independent_replication=round(192000*scale+9500*row["annual_candidate_dossiers"]*scale)
            prequalification=round(row["preparation"]/(OPENING-YEAR_ZERO)) if not age else 0
            appropriated=round(row["common_public_appropriation"]*min(1,scale+.24)) if age else 0
            partner=round(budgeted_verified*row["funding_per_covered_lane"])
            funding=appropriated+partner
            outlay=research+fixed+instruments+connections+independent_replication+prequalification
            wc=round(outlay*.08) if age else 0
            net=funding-outlay+previous_wc-wc
            cash+=net
            npv+=net/(1+RATE)**(y-YEAR_ZERO)
            gap=max(gap,-cash)
            previous_wc,last_lanes=wc,lanes
            yield dict(case=row["case"],year=y,operating_year=age,nominal_2027_2036_lane_years=required,
                       connected_lanes=lanes,planned_cumulative_audit_capacity=lane_process,
                       target_adequate_lane_years_by_calendar=budgeted_verified,
                       can_plan_national_coverage=bool(budgeted_verified==required and y>=TARGET),
                       staffed_annual_assurance_hours=reviewers,externally_reviewed_candidates_budget=round(row["annual_candidate_dossiers"]*scale),
                       partner_sources_per_lane_year=row["partner_sources_per_lane_year"],public_appropriation=appropriated,
                       partner_utilities_and_university_funding=partner,total_funding=funding,prequalification=prequalification,
                       annual_platform_and_org=fixed,direct_review_cost=research,
                       incremental_observation_device_cost=instruments,connection_capital=connections,
                       outside_replication_cost=independent_replication,total_outlay=outlay,working_cash=wc,
                       annual_net=net,cumulative_cash=cash,npv_net_funding=round(npv),peak_funding=gap)


def scale_checks():
    for area in (10000,25000,50000):
        for baseline in (1,5,10,25,50):
            increase=baseline*.20
            yield dict(region_km2=area,positive_counterfactual_mm=baseline,threshold_increment_mm=increase,
                       additional_water_m3=round(area*increase*1000),attribution_assumed_only=True)


def commercial(offers):
    for p in offers:
        term=dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in SCENARIOS:
            offer={**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                   "fixed_opex_annual_growth":.025}
            case=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us,ex=plan_account_sales(offer,case,YEARS)
            if late:
                share=1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i]=round(us[i]*share),round(ex[i]*share)
            for row in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**row)


def markets(offers):
    for p in offers:
        us,ex,price=p["us_buyers"],p["export_buyers"],p["annual_us_fee"]
        yield dict(offer=p["offer"],assumed_us_buyers=us,assumed_global_buyers=us+ex,annual_us_TAM=us*price,
                   annual_global_TAM=round((us+ex*p["export_price_fraction"])*price))


def forecast():
    for case,absent in (("restricted",.99933),("central",.997115),("fast_installation",.98152)):
        yield dict(case=case,absent=absent,present=round(1-absent,6),unresolved="unmodeled")


def main():
    inputs=load("offers.csv")
    local=list(institute(load("cases.csv")))
    sales=list(commercial(inputs))
    outputs=dict(programme_finance=local,finance_2036=[r for r in local if r["year"]==TARGET],
                 finance_year_10=[r for r in local if r["year"]==OPENING+YEARS-1],
                 adjacent_sales=sales,adjacent_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 adjacent_year_10=[r for r in sales if r["operating_year"]==YEARS],
                 markets=list(markets(inputs)),scale_check=list(scale_checks()),approved_forecast=list(forecast()))
    for filename,rows in outputs.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
