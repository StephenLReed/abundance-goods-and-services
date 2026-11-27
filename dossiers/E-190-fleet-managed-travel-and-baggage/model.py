"""Replay projected itinerary operations and distinct travel providers."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import travel_budgets, joint_qualification
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(filename):
    with (HERE/filename).open(newline="") as file:
        return [{k:value(k,v) for k,v in row.items()} for row in DictReader(file)]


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


def adoption(inputs):
    planners=("booking_weakest_route_pass","early_custody_weakest_route_joint","auto_pack_weakest_route_joint",
              "room_weakest_route_joint","complete_weakest_route_joint","arrival_home_strict_joint",
              "normal_storage_joint","automated_return_joint","cross_border_joint")
    for p in inputs:
        for year,ramp in enumerate(RAMP,2028):
            q2=round(ramp*p["distinct_eligible_customers_q2"])
            q4=round(ramp*p["distinct_eligible_customers_q4"])
            rate=p["complete_weakest_route_joint"]
            exact=round(min(q2,q4)*rate)
            scales=(p["providers"]>=2 and min(q2,q4)>=1000
                    and round(min(q2,q4)*p["minimum_provider_customer_fraction"])>=100)
            floors={k+"_numeric":scales and p[k]>=.9 for k in planners}
            yield dict(case=p["case"],year=year,annual_paid_workflow_trips=round(ramp*p["annual_us_paid_workflow_trips"]),
                       equipped_original_trip_opportunities=round(ramp*p["annual_fully_equipped_original_trips"]),
                       independent_provider_positions=p["providers"],distinct_customer_candidates_q2=q2,
                       distinct_customer_candidates_q4=q4,min_q_exact_qualification_planning=exact if floors["complete_weakest_route_joint_numeric"] else 0,
                       weakest_route_complete_planning_rate=rate,**floors)


def forecast():
    rows=(("restricted",.65240,.33972,.09502,.02605,.00884,.00256,.00071,.00080,.00124,.78302,.18941),
          ("central",.871,.64625,.32440,.17422,.09954,.04579,.02389,.02887,.03086,.82842,.06915),
          ("fast_transfer",.98554,.92749,.77990,.64518,.55057,.43495,.30832,.35236,.33585,.44045,.00885))
    for name,book,early,pack,room,full,ordinary,border,by_return,return_auto,human,traveler in rows:
        yield dict(case=name,booking=book,early_verified_bag=early,physical_auto_packing=pack,early_verified_room=room,
                   complete_return_laundry=full,origin_ordinary_storage=ordinary,cross_border=border,
                   laundry_ready_by_return=by_return,largely_automated_return=return_auto,
                   ordered_staffed=human,ordered_traveler=traveler)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    scenarios=list(adoption(load("horizon.csv")))
    outputs=dict(adoption=scenarios,adoption_2036=[r for r in scenarios if r["year"]==TARGET],
                 sales_cash=sales,sales_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 schedules=list(travel_budgets()),whole_trip_reliability=list(joint_qualification()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
