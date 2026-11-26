"""Orbital passenger, commissioned-invitation and supporting business calculations."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sys

import engineering as e

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

START, TARGET, TERM, REAL_RATE=2027,2036,10,0.12


@dataclass(frozen=True)
class Case:
    label: str
    market: str
    readiness_delay: int
    robotics: int
    price: float
    cost: float
    conversion: float
    sponsor: float


CASES = (
    Case("base","base",0,2042,0.98,1.07,1,0.90),
    Case("central","central",0,2035,1,1,1,1),
    Case("market_expansion","high",0,2031,0.96,0.91,1,1),
    Case("delayed_station_weak_bookings","central",3,2046,0.93,1.15,0.68,0.60),
    Case("central_delayed_robotics","central",0,2045,1,1.03,1,1),
    Case("expansion_delayed_robotics","high",0,2045,0.96,1.02,1,1),
)


def read(name,text,decimals=()):
    with (HERE/name).open(newline="") as f:
        for row in DictReader(f):
            yield {k:v if k in text else float(v) if k in decimals else int(v) for k,v in row.items()}


def nearest(value):
    return int(Decimal(str(value)).quantize(Decimal("1"),rounding=ROUND_HALF_UP))


def mission_offer(x,c):
    first=x[f"{c.market}_launch_year"]+c.readiness_delay
    target=x[f"{c.market}_booked_departures"]
    available_windows=x["high_eligible_transport_and_return_windows" if c.market=="high" else "central_eligible_transport_and_return_windows"]
    dock_windows=x["annual_compatible_dock_windows_high" if c.market=="high" else "annual_compatible_dock_windows_central"]
    station=x["station_visit"]=="yes"
    base_fill=x[f"{c.market}_guest_demand_fill"]
    cash=pv=peak=previous_wc=0
    for year in range(START,first+TERM):
        launch_slots=port_slots=completed=eligible_guests=unsold=0
        programme=x["standing_program_annual_fixed"]*c.cost
        engineering=0
        if year<first:
            engineering=x["initial_booking_and_safety_integration"]*c.cost/(first-START)
            programme*=0.42
        else:
            index=(year-first+1)/max(1,TARGET-first+1)
            requested=min(target,nearest(target*index))
            launch_slots=max(0,available_windows-(1 if c.readiness_delay else 0))
            port_slots=max(0,dock_windows-(1 if c.readiness_delay else 0)) if station else launch_slots
            completed=min(requested, launch_slots, port_slots)
            if c.readiness_delay and completed>1:
                completed-=1
            nominated=x["max_seats_reserved_per_launch"]*completed
            eligible_guests=min(nominated,nearest(nominated*base_fill*c.conversion))
            unsold=nominated-eligible_guests
        ticketing=eligible_guests*x["retail_ticket_2026_usd"]*c.price
        sponsor=x["net_station_mission_sponsorship"]*completed*c.sponsor
        costs_for_qualifying_mission=x["nominal_aligned_mission_cost"]*c.cost
        floor_guest_cost=x["embarked_guest_variable_cost"]+x["guest_stay_days"]*x["per_guest_station_day_cost"]
        servicing_discount=1-x["dedicated_spend_fraction_2030s_automation"] if year>=c.robotics else 1
        flight_expense=completed*costs_for_qualifying_mission
        guest_expense=eligible_guests*floor_guest_cost*c.cost*servicing_discount
        total=flight_expense+guest_expense+programme+engineering
        # Segregated refundable deposits are excluded from sales. Cash here
        # finances finalized transport commitments and delivered guest places.
        wc=(ticketing+sponsor)*0.085
        delta=ticketing+sponsor-total-(wc-previous_wc)
        previous_wc=wc
        cash+=delta
        peak=max(peak,-cash)
        pv+=delta/(1+REAL_RATE)**(year-START)
        yield {
            "offer":x["offer"],"case":c.label,"year":year,"commercial_year":max(0,year-first+1),
            "eligible_launch_and_recovery_blocks":launch_slots,"usable_whole_docking_windows":port_slots if station else "",
            "completed_missions":completed,"paid_eligible_discretionary_guests":eligible_guests,"unsold_qualifying_berths":unsold,
            "actively_reserved_docked_days":completed*x["buffered_dock_days"],
            "billable_guest_nights_aboard_station":eligible_guests*x["guest_stay_days"],
            "paid_seat_revenue":round(ticketing),"independent_committed_sponsor_revenue":round(sponsor),
            "gross_receipts":round(ticketing+sponsor),"transport_and_allocated_station_cost":round(flight_expense),
            "prelaunch_integration":round(engineering),"outlay_before_working_capital":round(total),
            "net_cash":round(delta),"peak_external_cash":round(peak),"npv_as_of_2027":round(pv),
        }


def arr_market(products,support):
    for x in products:
        us=x["us_annual_paying_seat_addressable"]
        g=us+x["other_country_seat_addressable"]
        yield {"offer":x["offer"],"measurement":"annual_candidate_paying_seats",
               "us_scope_size":us,"international_inclusive_scope_size":g,
               "annual_us_list_value":us*x["retail_ticket_2026_usd"],"annual_global_at_us_list":g*x["retail_ticket_2026_usd"]}
    for x in support:
        us=x["serviceable_us_stock"]
        g=us+x["serviceable_foreign_stock"]
        yield {"offer":x["offer"],"measurement":"recurring_independent_enterprise_accounts",
               "us_scope_size":us,"international_inclusive_scope_size":g,"annual_us_list_value":us*x["annual_fee"],"annual_global_at_us_list":g*x["annual_fee"]}


def support_flow(x,c):
    first=x["first_year"]+c.readiness_delay
    ceiling=x["high_us"] if c.market=="high" else x["central_us"]*(0.5 if c.market=="base" else 1)
    target=nearest(ceiling*c.conversion)
    goals=(min(x["serviceable_us_stock"],target),min(x["serviceable_foreign_stock"],nearest(target*1.18)))
    stock=(0,0)
    wc=cash=peak=pv=0
    for year in range(START,first+TERM):
        adds=(0,0)
        active_contract_years=0
        if year>=first:
            ramp=min(1,(year-first+1)/max(2,TARGET-first+1))
            keep=tuple(nearest(a*.94) for a in stock)
            adds=tuple(max(0,nearest(n*ramp)-old) for n,old in zip(goals,keep))
            latest=tuple(a+b for a,b in zip(keep,adds))
            active_contract_years=(sum(stock)+sum(latest))/2
            stock=latest
        fixed=x["program_annual_fixed"]*(1 if year>=first else .45)
        setup=x["program_development"]/(first-START) if year<first else 0
        supplier_cost=1.0 if year<c.robotics else .88
        cost=(sum(adds)*x["install_cost"]*supplier_cost+active_contract_years*x["annual_in_service_cost"]+fixed+setup)*c.cost
        sales=(sum(adds)*x["initial_case"]+active_contract_years*x["annual_fee"])*c.price
        old_wc,wc=wc,sales*.063
        delta=sales-cost-(wc-old_wc)
        cash+=delta
        peak=max(peak,-cash)
        pv+=delta/(1+REAL_RATE)**(year-START)
        yield {"offer":x["offer"],"case":c.label,"year":year,"commercial_year":max(0,year-first+1),
               "us_active_accounts":stock[0],"foreign_active_accounts":stock[1],"gross_receipts":round(sales),
               "outlay_before_working_capital":round(cost),"net_cash":round(delta),"peak_external_cash":round(peak),"npv_as_of_2027":round(pv)}


def invitation_program():
    for label,release,paid_per,hosted_per,annual,fee,existing_flight_cost,share in (
        ("canon_hosted_on_externally_funded_supply_flights",2036,0,3,2,0,4_000_000,0),
        ("canon_hosted_with_full_stated_flight_cost_allocated_to_guests",2036,0,3,2,0,4_000_000,1),
        ("external_destination_with_conservative_standalone_charter",2036,0,3,2,0,76_000_000,1),
        ("optional_paid_extension_sharing_canon_flights",2036,2,2,2,9_000_000,4_000_000,0),
        ("external_habitat_or_service_clearance_late",2040,0,3,2,0,4_000_000,0),
        ("hosted_if_return_and_one_launch_option_lapses",2036,0,3,1,0,4_000_000,0),
    ):
        accumulated=pv=peak=0
        for year in range(START,release+TERM):
            missions=annual if year>=release else 0
            pre=15_500_000/(2035-START) if year<2035 else 0
            held=4_800_000 if 2035<=year<release else 0
            integration=48_000_000 if year==release else 0
            flight_allocation=existing_flight_cost*missions*share
            recurring=flight_allocation + 1_900_000*(paid_per+hosted_per)*missions+(9_800_000 if missions else 0)
            revenue=missions*paid_per*fee
            net=recurring+pre+held+integration-revenue
            accumulated+=net
            peak=max(peak,accumulated)
            pv+=net/1.09**(year-START)
            yield {"scope":label,"year":year,"release_year":release,"completed_launches":missions,
                   "eligible_paid_seats":paid_per*missions,"invited_visitors_with_no_paid_seat":hosted_per*missions,
                   "private_seat_revenue":revenue,"hotel_interface_and_visitor_conformance_capital":round(pre+integration),
                   "committed_return_readiness_and_deferral_cost":held,
                   "whole_flight_reference_cost_before_guest_allocation":existing_flight_cost*missions,
                   "transport_cost_charged_to_guest_program":flight_allocation,
                   "route_station_and_guest_service_outlay":round(recurring),
                   "uncovered_cost_owner_must_disburse":round(net),"present_value_cumulative_owner_disbursement_2027":round(pv),
                   "peak_owner_external_funding":round(peak)}


def summary(rows):
    groups=defaultdict(list)
    for row in rows:
        groups[row["offer"],row["case"]].append(row)
    for records in groups.values():
        end=records[-1]
        target=next(r for r in records if r["year"]==TARGET)
        yield {**target,"ten_year_full_term_npv_2027":end["npv_as_of_2027"],"ten_year_peak_external_cash":end["peak_external_cash"]}


def adoption():
    for r in read("series_assumptions.csv",{"case","station_scope","exact_Halo_external_dependency","flights_would_run_for_external_service"}):
        missions=r["launches_completed_2036"]
        yield {**r,"total_private_paid_discretionary_visitors":missions*r["average_executed_paid_guests_per_departure"],
               "total_privately_hosted_visitors":missions*r["average_invited_guests_per_departure"],
               "gross_visitor_port_days":missions*(r["station_stay_days_per_visit"]+r["extra_schedule_days_per_docked_visit"])}


def contracted_cover_stress(flights):
    x=next(r for r in flights if r["offer"]=="repeat_shared_commercial_station_service")
    for eligible in (1,2):
        for sponsor_fraction in (0,0.6,1):
            guest=x["embarked_guest_variable_cost"]+x["guest_stay_days"]*x["per_guest_station_day_cost"]
            cost=x["nominal_aligned_mission_cost"]+x["standing_program_annual_fixed"]/2+eligible*guest
            funded=x["net_station_mission_sponsorship"]*sponsor_fraction
            revenue=eligible*x["retail_ticket_2026_usd"]+funded
            yield {"actual_paid_guests_per_mission":eligible,"conditional_sponsor_cash":round(funded),
                   "operating_cost_at_two_flights_annually_before_new_capital":round(cost),
                   "received_guest_and_verified_sponsor_cash":round(revenue),"mission_cash_gap":round(max(0,cost-revenue)),
                   "required_all_in_guest_fare_before_capital":round((cost-funded)/eligible)}


def main():
    flights=list(read("commercial_assumptions.csv",{"offer","station_visit"},{"base_guest_demand_fill","central_guest_demand_fill","high_guest_demand_fill","dedicated_spend_fraction_2030s_automation"}))
    support=list(read("support_assumptions.csv",{"offer","unit"}))
    orbital=[r for x in flights for c in CASES for r in mission_offer(x,c)]
    sellers=[r for x in support for c in CASES for r in support_flow(x,c)]
    tables={"approved_original_forecast":list(e.forecast()),"price_and_guest_capacity":list(e.mission_budget_ceiling()),
            "port_day_and_safety_allocations":list(e.ports()),"contiguous_visitor_slots":list(e.contiguous_windows()),
            "adoption_and_hosted_cases":list(adoption()),"addressable_scopes":list(arr_market(flights,support)),
            "commercial_missions_ten_year_cash":orbital,"commercial_mission_summary":list(summary(orbital)),
            "support_business_cash":sellers,"support_business_summary":list(summary(sellers)),
            "external_halo_guest_service_funding":list(invitation_program()),
            "shared_mission_sponsor_and_fill_stress":list(contracted_cover_stress(flights))}
    for key,rows in tables.items():
        write_rows(HERE/"projections"/f"{key}.csv",rows)


if __name__=="__main__":
    main()
