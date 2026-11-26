"""Score original passenger and cargo operations at two separately completed events."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date

START, END = date(2036, 1, 1), date(2036, 12, 31)


@dataclass(frozen=True)
class Event:
    code: str
    day: date
    lawful_us_venue_and_offsite_terminal: bool
    completed_and_independently_logged: bool
    declared_before_dispatch: bool
    window_start_minute: float


@dataclass(frozen=True)
class Leg:
    original_id: str
    event: str
    mode: str
    actual_original_inbound_venue_delivery: bool
    independently_verified_authorized_offsite_route: bool
    actual_arrival_minute: float
    unique_guest_ids: tuple[str, ...] = ()
    active_or_standby_flight_pilot_aboard: bool = False
    cargo_only: bool = False
    cargo_flight_crew_aboard: bool = False
    auxiliary_activity: str = ""
    approved_delivery_method: bool = False
    independently_manifested_delivered_loads: tuple[tuple[str, float], ...] = ()


def require_unique(ids, kind):
    values = list(ids)
    if len(set(values)) != len(values):
        raise ValueError(f"Duplicated original {kind}")


def window_result(legs, start, minutes, minimum_legs=0):
    guests = sum(len(row.unique_guest_ids) for row in legs)
    in_window = sum(len(row.unique_guest_ids) for row in legs
                    if start <= row.actual_arrival_minute <= start+minutes)
    return len(legs)>=minimum_legs and guests>=400 and 5*in_window>=4*guests, guests, in_window


def measure_event(event, records):
    actual = [r for r in records if r.actual_original_inbound_venue_delivery]
    all_air = [r for r in actual if r.mode=="vertical_air" and r.unique_guest_ids]
    eligible_air = [r for r in all_air if r.independently_verified_authorized_offsite_route]
    surface = [r for r in actual if r.mode=="surface" and r.unique_guest_ids
               and r.independently_verified_authorized_offsite_route]
    legal_cargo = [r for r in actual if r.cargo_only and r.approved_delivery_method and not r.unique_guest_ids
                   and r.independently_verified_authorized_offsite_route
                   and r.independently_manifested_delivered_loads
                   and all(kg>0 for _,kg in r.independently_manifested_delivered_loads)]
    air_cargo = [r for r in legal_cargo if r.mode=="vertical_air"
                 and not r.active_or_standby_flight_pilot_aboard and not r.cargo_flight_crew_aboard]
    ground_cargo = [r for r in legal_cargo if r.mode=="surface"]
    require_unique((g for r in (*all_air,*surface) for g in r.unique_guest_ids), "event guest arrival")
    require_unique((i for r in legal_cargo for i,_ in r.independently_manifested_delivered_loads), "cargo manifest unit")
    air_kg = sum(kg for r in air_cargo for _,kg in r.independently_manifested_delivered_loads)
    ground_kg = sum(kg for r in ground_cargo for _,kg in r.independently_manifested_delivered_loads)
    eligible_guest_count = sum(len(r.unique_guest_ids) for r in eligible_air)
    air_volume = eligible_guest_count>=400 and len(eligible_air)>=90

    def within_air(minutes):
        qualified,_,_ = window_result(all_air, event.window_start_minute, minutes)
        return air_volume and qualified

    within120 = within_air(120)
    cargo_ok = len(air_cargo)>=10 and air_kg>=1000
    _, air_guest_total, air_guest_peak = window_result(all_air,event.window_start_minute,120)
    ground_guests,_,_ = window_result(surface,event.window_start_minute,120)
    return {
        "auxiliary_return_and_reposition_legs": sum(
            r.auxiliary_activity in {"return", "reposition"} for r in records if not r.actual_original_inbound_venue_delivery
        ),
        "eligible_air_guests": eligible_guest_count, "all_actual_air_guest_denominator": air_guest_total,
        "all_air_guests_within_declared_two_hours": air_guest_peak,
        "ordinary_occupied_inbound_air_legs": len(eligible_air), "guest_air_qualified": within120,
        "uncrewed_authorized_cargo_only_legs": len(air_cargo),"delivered_cargo_air_kg": round(air_kg,3),
        "delivered_cargo_surface_kg": round(ground_kg,3),
        "linked_air_guest_and_air_cargo": within120 and cargo_ok,
        "pilotless_guest_and_air_cargo": within120 and cargo_ok and all(
            not r.active_or_standby_flight_pilot_aboard for r in eligible_air),
        "linked_at_least_100_guest_legs": within120 and cargo_ok and len(eligible_air)>=100,
        "linked_90_min_window": within_air(90) and cargo_ok,
        "linked_three_hour_window": within_air(180) and cargo_ok,
        "air_guests_surface_cargo": within120 and ground_kg>=1000,
        "surface_guests_and_surface_cargo": ground_guests and ground_kg>=1000,
    }


EVENT_KEYS = (
    "guest_air_qualified","linked_air_guest_and_air_cargo","pilotless_guest_and_air_cargo",
    "linked_at_least_100_guest_legs","linked_90_min_window","linked_three_hour_window",
    "air_guests_surface_cargo","surface_guests_and_surface_cargo",
)


def score(events, movements):
    require_unique((e.code for e in events),"event identifier")
    require_unique((m.original_id for m in movements),"flight or ground trip")
    eligible = {e.code:e for e in events if START<=e.day<=END and e.lawful_us_venue_and_offsite_terminal
                and e.completed_and_independently_logged and e.declared_before_dispatch}
    grouped = defaultdict(list)
    for leg in movements:
        if leg.event in eligible:
            grouped[leg.event].append(leg)
    detail = {code:measure_event(event,grouped[code]) for code,event in eligible.items()}
    result = {k:sum(r[k] for r in detail.values())>=2 for k in EVENT_KEYS}
    return result, detail


def examples():
    events = tuple(Event(f"evt-{i}",date(2036,4+i,2),True,True,True,100) for i in range(2))
    passenger = tuple(
        Leg(f"p-{e.code}-{i}",e.code,"vertical_air",True,True,100+(i%80) if i<80 else 235,
            tuple(f"guest-{i}-{k}" for k in range(4)))
        for e in events for i in range(100)
    )
    cargo = tuple(
        Leg(f"c-{e.code}-{i}",e.code,"vertical_air",True,True,40,cargo_only=True,approved_delivery_method=True,
            independently_manifested_delivered_loads=((f"crate-{i}",100),))
        for e in events for i in range(10)
    )
    cases = {
        "both_events_at_exact_guest_and_cargo_thresholds":(events,passenger+cargo),
        "only_one_event_has_cargo":(events,passenger+cargo[:-1]),
        "400_guests_not_enough_if_89_legs":(events,tuple(
            Leg(f"wide-{e.code}-{i}",e.code,"vertical_air",True,True,130,
                tuple(f"guest-{i}-{k}" for k in range(5))) for e in events for i in range(89)
        )+cargo),
        "outside_window_increases_all_guest_denominator":(events,passenger+cargo+(
            Leg("late-charter",events[0].code,"vertical_air",True,False,231,("other-guest",)),
        )),
        "one_loaded_leg_has_standby_pilot":(events,(replace(passenger[0],active_or_standby_flight_pilot_aboard=True),
                                                    *passenger[1:],*cargo)),
        "one_cargo_flight_has_crew":(events,passenger+(replace(cargo[0],cargo_flight_crew_aboard=True),
                                                     *cargo[1:])),
        "one_guest_leg_arrives_after_90_but_inside_120":(events,(replace(
            passenger[0],actual_arrival_minute=196),*passenger[1:],*cargo)),
        "no_movement_reposition_cannot_add_guests":(events,passenger[:-1]+cargo+(
            replace(passenger[-1], original_id="return_actual", actual_original_inbound_venue_delivery=False,
                    auxiliary_activity="return"),
        )),
        "cargo_time_outside_guest_window_is_permitted":(events,passenger+tuple(replace(r,actual_arrival_minute=300) for r in cargo)),
        "cargo_just_below_one_ton_at_first_event":(events,passenger+(replace(
            cargo[0],independently_manifested_delivered_loads=(("crate-0",99.9),)),*cargo[1:])),
        "second_window_declared_after_dispatch":((events[0],replace(events[1],declared_before_dispatch=False)),passenger+cargo),
        "air_guests_and_one_surface_cargo_delivery_per_event":(events,passenger+tuple(replace(
            r,mode="surface",independently_manifested_delivered_loads=(("whole-surface-load",1000),))
            for r in (cargo[0],cargo[10]))),
        "all_surface_with_matching_origin_and_cargo":(events,tuple(replace(r,mode="surface") for r in passenger+cargo)),
    }
    return {name:score(*inputs)[0] for name,inputs in cases.items()}
