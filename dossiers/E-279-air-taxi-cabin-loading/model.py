"""Replay cabin turns, qualified ground capacity and equipment finance."""

from csv import DictReader
from math import ceil
from pathlib import Path
import sys

from acceptance import Assistance, Leg, Service, Turn

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

RAMP=(.018,.047,.096,.169,.261,.382,.545,.744,1,1.15)


def load(name):
    with (HERE/name).open(newline="") as stream:
        return [{k:v if k in {"case","offer"} else float(v) for k,v in row.items()} for row in DictReader(stream)]


def service(p,staffed=False):
    crew=bool(p["pilot_aboard"])
    value=p["qualified_trial_legs"]
    possible=tuple(Leg(f"paid-{i}",f"tail-{i%2}",("A","B" if i%2 else "C"),36 if i%2 else 53,True,
                       i<124,True,crew) for i in range(int(value)))
    final=p["four_place_clock_pass"] if not staffed else 47
    fast=p["four_place_fast_pass"]
    turns=tuple(Turn(f"{site}-{season}-{i}",site,season,i,10 if i<=fast else 17 if i<=final else None,
                      True, i<=final,crew,i<=final,not staffed and i<=final,i<=final,i<=final)
                for site in ("A","B") for season in ("summer","winter") for i in range(1,51))
    ordinary=p["assist_pass"] if not staffed else 22
    assisted=tuple(Assistance(f"request-{i}",i<ordinary,bool(p["powered_assist"]) and i<ordinary,"A" if i%2 else "B")
                   for i in range(24))
    return Service(int(p["max_place"]),int(p["load_limit"]),True,True,True,possible,turns,assisted,True)


def qualification(cases):
    for p in cases:
        automated=service(p)
        staffed=service(p,True)
        full=automated.full()
        yield dict(case=p["case"],technical_four_places=automated.independent_authority_and_loaded_egress and automated.load_kg>=400,
                   ordinary_paid_four_places=automated.route(4,False),complete_four_place_20min=full,
                   same_four_place_12min=automated.full(minutes=12),five_place=automated.full(places=5),
                   accessible_powered=automated.full(powered=True),same_pilotless=automated.full(crewless=True),
                   ordered_staffed=staffed.full(auto=False) and not full)


def adoption(cases):
    for p in cases:
        last=0
        for yr,f in enumerate(RAMP,2028):
            potential=p["available_loading_sites"]*p["sites_share"]
            approved=round(potential*f)
            new=max(0,approved-round(.94*last))
            rotations=round(approved*p["days"]*p["repeat_turns_each_day"]*p["completed_fraction"])
            last=approved
            yield dict(case=p["case"],year=yr,sites_active=approved,new_or_replacement_installations=new,
                       verified_supported_turns_per_year_if_operational=rotations,
                       piloted_compatible_aircraft=round(p["pilot_tails"]*f),
                       pilotless_compatible_aircraft=round(p["crewless_tails"]*f) if yr>=2033 else 0,
                       fraction_of_available_sites_to_reach_high=p["target_sites"]/p["available_loading_sites"])


def mechanics():
    for seats in (4,5):
        for status in ("piloted","pilotless"):
            people=(85*seats,100*seats)
            pilot=90 if status=="piloted" else 0
            for bag_rate,other in ((.95,.97),(.98,.95),(.995,.98)):
                yield dict(passenger_positions=seats,configuration=status,min_loaded_kg_including_pilot=people[0]+pilot,
                           max_loaded_kg_including_pilot=people[1]+pilot,
                           per_bag_success=bag_rate,complete_handling_if_independent=bag_rate**seats,
                           all_other_jobs_pass_probability=other,
                           complete_turn_if_independent=bag_rate**seats*other,
                           per_bag_to_reach_90pct_if_remaining_jobs_at_given_rate=(.9/other)**(1/seats),
                           stands_for_400_people_in_2h_at_7min_and_80pct=ceil((400/(.8*seats))*7/(.8*120)))


def workflow():
    for name,bags,energy,clear in (("fast",6,8,3),("ordinary",8,12,3),("pressure",12,18,4)):
        yield dict(case=name,bag_and_boarding_minutes=bags,energy_due_minutes=energy,final_checks_minutes=clear,
                   serial_minutes=bags+energy+clear,approved_parallel_minutes=max(bags,energy)+clear)


def finance(offers,stock):
    variants=(("base","base",.83,1.08,False),("central","central",1,1,False),
              ("depicted_high","high",1,.95,False),("central_delayed","central",.65,1.1,False),
              ("central_staffed","central",.83,1.04,True),("central_shared_facility","central",1,1,False))
    for p in offers:
        offer=p["offer"]
        for label,case,demand,cost,staffed in variants:
            shared=label=="central_shared_facility" and "service" in offer
            cash=npv=-p["capex"]*(.32 if shared else 1)
            peak=-cash
            prior_wc=0
            for row in (x for x in stock if x["case"]==case):
                yr=row["year"]
                base=row["sites_active"]*1.4 if "service" in offer else row["new_or_replacement_installations"]*(3.6 if "access" in offer else 2.2)
                units=round(base*p["us_share"]*demand)
                export=round(units*p["export_share"]) if yr>=p["export_year"] else 0
                revenue=p["net_price"]*(units+p["export_price"]*export)
                direct=sum(p[k] for k in ("bom","assembly","delivery","support"))*cost
                if staffed and yr>=2033:
                    direct*=1+p["robot_late_cost"]
                variable=direct*(units+export)
                fixed=p["fixed_opex"]*1.025**(yr-2028)*(.38 if shared else 1)
                capex=p["capex_per_unit"]*(units+export)
                wc=.085*revenue
                flow=revenue-variable-fixed-capex-(wc-prior_wc)
                prior_wc=wc
                cash+=flow
                peak=max(peak,-cash)
                npv+=flow/1.12**(yr-2027)
                yield dict(offer=offer,case=label,year=yr,us_units=units,foreign_units=export,
                           revenue=round(revenue),variable=round(variable),fixed=round(fixed),capex=round(capex),
                           operating_cash=round(flow),peak_funding=round(peak),npv=round(npv))


def market(offers):
    for p in offers:
        yield dict(offer=p["offer"],us_annual_units=p["us_tam"],global_annual_units=p["us_tam"]+p["export_tam"],
                   us_tam=p["net_price"]*p["us_tam"],
                   global_tam=round(p["net_price"]*(p["us_tam"]+p["export_tam"]*p["export_price"])))


def official():
    vals=(("low",.7075,.4061,.1889,.0855,.0168,.0097,.0343,.0020,.0014,.1907),
          ("central",.8463,.6430,.4385,.2783,.0872,.0602,.1209,.0266,.0202,.3166),
          ("high",.9462,.8849,.7935,.6655,.3043,.2488,.3142,.1990,.1546,.3166))
    for c,tech,paid,auto,main,five,lift,fast,unpaired,same,staff in vals:
        yield dict(source_case=c,technical=tech,paid=paid,handling=auto,full_twenty=main,five=five,
                   powered_transfer=lift,full_twelve=fast,separate_pilotless_overlap=unpaired,
                   same_pilotless=same,ordered_staffed=staff)


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    stock=list(adoption(cases))
    cash=list(finance(offers,stock))
    reports=dict(qualification=list(qualification(cases)),adoption=stock,payload_and_turn_reliability=list(mechanics()),
                 work_sequence=list(workflow()),market=list(market(offers)),approved_forecast=list(official()),
                 annual_cash=cash,commercial_2036=[r for r in cash if r["year"]==2036],
                 commercial_year_10=[r for r in cash if r["year"]==2037])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
