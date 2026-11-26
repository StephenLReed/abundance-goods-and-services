"""Score E-110 authority and completed original service records, not flight safety."""
from dataclasses import dataclass, replace
from datetime import date

CUTOFF = date(2036,12,31)


@dataclass(frozen=True)
class Airframe:
    tail: str
    approved_model: str
    actual_configuration_verified: bool
    maximum_takeoff_lb: int
    passenger_seats: int
    approved_type_data: bool
    installed_cockpit_or_pilot_station_or_controls: bool
    approved_design_effective: date = date(2036, 1, 1)


@dataclass(frozen=True)
class Leg:
    original_leg: str
    on: date
    serial_airframe: str
    operator: str
    depart: str
    arrive: str
    actual_distance_nautical_miles: int
    approved_normal_civil_authority_for_this_date_and_route: bool
    domestic_ifr: bool
    true_departure_stand_to_arrival_stand: bool
    ordinary_passengers: bool
    loaded_nonpassenger_service: bool
    routine_remote_piloting: bool
    remote_emergency_intervention: bool = False
    independent_operator_group: str | None = None


def score(airframes, legs, as_of=CUTOFF):
    physical = {a.tail:a for a in airframes}
    if len(physical)!=len(airframes) or len({row.original_leg for row in legs})!=len(legs):
        raise ValueError("Retain unique original airframe and completed-leg identities")
    earliest = as_of.replace(year=as_of.year-1)
    normal = [
        leg for leg in legs if earliest < leg.on <= as_of <= CUTOFF
        and leg.approved_normal_civil_authority_for_this_date_and_route
        and leg.domestic_ifr and leg.true_departure_stand_to_arrival_stand
        and leg.depart!=leg.arrive and leg.serial_airframe in physical
        and physical[leg.serial_airframe].actual_configuration_verified
        and physical[leg.serial_airframe].approved_type_data
        and physical[leg.serial_airframe].approved_design_effective <= leg.on
    ]

    def models(scope, minimum_weight, allow_routine_remote=True):
        by_model = {}
        for row in normal:
            frame = physical[row.serial_airframe]
            if (
                row.ordinary_passengers and not row.loaded_nonpassenger_service
                and frame.maximum_takeoff_lb >= minimum_weight and frame.passenger_seats>=9
                and frame.installed_cockpit_or_pilot_station_or_controls==scope
                and (allow_routine_remote or not row.routine_remote_piloting)
            ):
                by_model.setdefault(frame.approved_model,[]).append(row)
        return by_model

    def sufficient(rows, required_operators):
        return (
            len(rows)>=50 and sum(r.actual_distance_nautical_miles>=500 for r in rows)>=10
            and len({r.serial_airframe for r in rows})>=2
            and len({airport for r in rows for airport in (r.depart,r.arrive)})>=3
            and len({r.independent_operator_group or r.operator for r in rows})>=required_operators
        )

    eligible = models(False,30000)
    larger = models(False,50000)
    monitored = models(False,30000,allow_routine_remote=False)
    nonpassenger = [
        row for row in normal if row.loaded_nonpassenger_service and not row.ordinary_passengers
        and physical[row.serial_airframe].maximum_takeoff_lb>=8000
        and row.routine_remote_piloting
    ]
    return {
        "normal_records":len(normal),
        "eligible_original_cockpit_free_passenger_legs":sum(map(len,eligible.values())),
        "remote_emergency_interventions_preserved":sum(x.remote_emergency_intervention for x in normal),
        "verified_exact_cockpit_free_scope":any(sufficient(rows,1) for rows in eligible.values()),
        "verified_two_operators_50000_lb":any(sufficient(rows,2) for rows in larger.values()),
        "verified_monitor_only_routine":any(sufficient(rows,1) for rows in monitored.values()),
        "independent_nonpassenger_scope":(
            len(nonpassenger)>=25
            and len({airport for r in nonpassenger for airport in (r.depart,r.arrive)})>=3
        )
    }


def examples():
    aircraft = (Airframe("N1","same model",True,55000,10,True,False),
                Airframe("N2","same model",True,55000,10,True,False))
    airports = ("airport_A","airport_B","airport_C")
    flights = tuple(
        Leg(str(i),date(2036,2+i%10,12),"N1" if i%2 else "N2","operator_A" if i%3 else "operator_B",
            airports[i%3],airports[(i+1)%3],520 if i%5==0 else 320,True,True,True,True,False,False,i==3)
        for i in range(55)
    )
    remotely = tuple(replace(leg,routine_remote_piloting=True) for leg in flights)
    no_approval = tuple(replace(leg,approved_normal_civil_authority_for_this_date_and_route=False) for leg in flights)
    return {
        "normal_qualified_monitor_only_and_two_operators":score(aircraft,flights),
        "routine_remote_piloting_still_counts_for_main":score(aircraft,remotely),
        "heavily_automated_with_retained_pilot_station":score(tuple(
            replace(a,installed_cockpit_or_pilot_station_or_controls=True) for a in aircraft
        ),flights),
        "flight_test_authority_does_not_qualify_for_routine_use":score(aircraft,no_approval),
        "gates_count_routes_at_actual_500_nautical_mile_boundary":score(aircraft,tuple(
            replace(leg,actual_distance_nautical_miles=min(leg.actual_distance_nautical_miles,499)) for leg in flights)),
        "same_operator_can_meet_main_but_not_two_operator_branch":score(aircraft,tuple(
            replace(leg,operator="single operator") for leg in flights)),
        "loaded_cargo_stands_in_its_own_scope":score(aircraft,tuple(
            replace(leg,ordinary_passengers=False,loaded_nonpassenger_service=True) for leg in remotely)),
        "same_class_but_different_approved_models":score((aircraft[0],replace(aircraft[1],approved_model="other model")),flights),
        "two_operator_names_same_independent_control":score(aircraft,tuple(
            replace(leg,independent_operator_group="one operating group") for leg in flights)),
        "no_retroactive_approved_design_evidence":score(tuple(
            replace(a,approved_design_effective=date(2036,11,15)) for a in aircraft
        ),flights),
        "exactly_meeting_nine_seats_weight_and_range":score(tuple(
            replace(a,maximum_takeoff_lb=30000,passenger_seats=9) for a in aircraft
        ),tuple(replace(leg,actual_distance_nautical_miles=min(leg.actual_distance_nautical_miles,500)) for leg in flights)),
        "only_one_airframe_carries_passengers":score(aircraft,tuple(
            replace(leg,ordinary_passengers=leg.serial_airframe=="N1") for leg in flights))
    }
