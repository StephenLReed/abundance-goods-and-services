"""Replay vehicle-qualified seats, original use and ten-year manufacturing cash."""

from csv import DictReader
from datetime import date
from pathlib import Path
import sys

from acceptance import Physical, Road, Carrier, Flight, SpaceUse, scheduled, orbital

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

RAMP=(.018,.047,.096,.169,.261,.382,.545,.744,1,1.15)


def load(name):
    with (HERE/name).open(newline="") as stream:
        return [{k:v if k in {"case","offer"} else float(v) for k,v in row.items()} for row in DictReader(stream)]


def proof(cases):
    for p in cases:
        portable=bool(p["consent_profiles"])
        physical=Physical(11.9,10.9,True,True,True,True,2.4,bool(p["road_cold"]))
        road=Road(p["road_sales_lower"],p["road_stock_lower"],128,2,True,True,physical,portable)
        alt=Road(.27,.12,128,2,True,True,Physical(12,11,True,True,True,False))
        flight_physical=Physical(11.4,10.5,True,True,True,True,2.5,bool(p["air_cold"]),p["air_neighbor_gap"])
        carriers=tuple(Carrier(v,v,frozenset(f"{v}-{i}" for i in range(int(p[f"carrier_{v}_paid"]))),
                            (25,25),(p[f"carrier_{v}_success"],p[f"carrier_{v}_success"]),True,True,
                            flight_physical,portable) for v in ("a","b"))
        flights=tuple(Flight(f"orbit-{i}","provider",date(2035+i//3,3+i%3,1),True,True,
                      tuple(SpaceUse(f"{i}-{j}",f"seat-{j}",mode,True,True,True) for j,mode in enumerate(("warm","cool"))),
                      physical,portable,f"device-{i%2}") for i in range(int(p["orbital_flights"])))
        plane=scheduled(carriers)
        orbital_main=orbital(flights)
        main=road.passes() and plane and orbital_main
        yield dict(case=p["case"],road=road.passes(),airline=plane,orbital=orbital_main,
                   refrigerated_road=road.passes() and physical.refrigerated(),refrigerated_air=scheduled(carriers,"cold"),
                   airline_paired=scheduled(carriers,"paired"),all_three=main,
                   all_three_with_private_fit=main and road.privately_portable_two_products
                        and scheduled(carriers,"recall") and orbital(flights,True),
                   ordered_localized_cabin=alt.passes("cabin") and not road.passes())


def adoption(cases):
    for p in cases:
        stock=p["first_qualifying_cars"]
        for yr in range(2028,2038):
            index=yr-2028
            position=min(1.12,(yr-2028)/8)
            share=p["earliest_share"]+position*(p["share_2036"]-p["earliest_share"])
            road=round(p["light_vehicle_sales"]*share)
            stock=round(stock*.98)+road
            aircraft=round(p["us_premium_eligible_airframes"]*p["us_premium_fleet_access"]*p["fleet_buys"]*RAMP[index])
            orbital_flights=round(p["orbital_flights"]*.5*RAMP[index]) if yr>=2034 else 0
            yield dict(case=p["case"],year=yr,road_new_two_positions=road,road_in_use_two_positions=stock,
                       road_share_in_stock=stock/p["light_stock"],road_new_share=share,
                       airframes_operating_qualified=aircraft,airline_installations_or_replacements=round(aircraft*32*.18),
                       orbital_passenger_flights_per_year=orbital_flights,
                       orbital_sold_modules=round(orbital_flights*3*1.25),
                       new_cars_high_objective_penetration=p["max_profiles_high_goal"]/p["light_vehicle_sales"])


def energy():
    for name,chairs,duty,hours in (("road",2,1,2),("premium_air",32,.5,8),("orbital",6,.75,6)):
        active=chairs*duty
        yield dict(setting=name,positions=chairs,simultaneous_fraction=duty,assumed_cooling_w_each=15,
                   assumed_input_w_each=35,net_device_heat_added_w=35*active,transfer_from_local_surface_w=15*active,
                   total_hot_side_w=50*active,input_kwh_for_declared_use=35*active*hours/1000)


def financial(offers,stock):
    scenarios=(("base","base",.82,1.07,False),("central","central",1,1,False),
               ("depicted_high","high",1,.94,False),("central_slow","central",.64,1.08,False),
               ("central_staffed","central",.82,1.03,True))
    for p in offers:
        offer=p["offer"]
        for label,case,demand,cost,staffed in scenarios:
            cash=npv=-p["capex"]
            peak=-cash
            prior_wc=0
            for row in (r for r in stock if r["case"]==case):
                year=row["year"]
                inputs=row["road_new_two_positions"] if "road" in offer else row["airline_installations_or_replacements"] if "airline" in offer else row["orbital_sold_modules"]
                units=round(min(p["us_tam"],inputs*p["us_share"]*demand))
                foreign=round(units*p["export_share"]) if year>=p["export_year"] else 0
                revenue=p["net_price"]*(units+p["export_price"]*foreign)
                term=sum(p[k] for k in ("bom","assembly","delivery","support"))*cost
                if staffed and year>=2033:
                    term*=1+p["robot_late_cost"]
                direct=term*(units+foreign)
                fixed=p["fixed_opex"]*1.025**(year-2028)
                capex=p["capex_per_unit"]*(units+foreign)
                wc=.085*revenue
                flow=revenue-direct-fixed-capex-(wc-prior_wc)
                prior_wc=wc
                cash+=flow
                peak=max(peak,-cash)
                npv+=flow/1.12**(year-2027)
                yield dict(offer=offer,case=label,year=year,us_units=units,foreign_units=foreign,
                           revenue=round(revenue),variable=round(direct),fixed=round(fixed),capex=round(capex),
                           operating_cash=round(flow),peak_funding=round(peak),npv=round(npv))


def market(offers):
    for p in offers:
        yield dict(offer=p["offer"],us_annual_units=p["us_tam"],global_annual_units=p["us_tam"]+p["export_tam"],
                   us_tam=p["net_price"]*p["us_tam"],
                   global_tam=round(p["net_price"]*(p["us_tam"]+p["export_tam"]*p["export_price"])))


def official():
    values=(("low",.4625,.3600,.0073,.1358,.0221,.1598,.0017,.00015,.0508),
            ("central",.7586,.6786,.0462,.3879,.1236,.4691,.0293,.0062,.1839),
            ("high",.9382,.8806,.1947,.6784,.4058,.7859,.1741,.0787,.3377))
    for c,road,air,space,road_cold,air_cold,pair,main,portable,alt in values:
        yield dict(case=c,road=road,airline=air,orbital=space,road_cold=road_cold,air_cold=air_cold,
                   paired_airline=pair,all_three=main,portable=portable,ordered_alternative=alt)


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    stock=list(adoption(cases))
    cash=list(financial(offers,stock))
    reports=dict(qualification=list(proof(cases)),adoption=stock,power_and_rejection=list(energy()),
                 market=list(market(offers)),approved_forecast=list(official()),annual_cash=cash,
                 commercial_2036=[r for r in cash if r["year"]==2036],commercial_year_10=[r for r in cash if r["year"]==2037])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
