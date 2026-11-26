"""Score E-111 synthetic propulsion, acoustic and same-aircraft mission records."""
from dataclasses import dataclass, replace
from datetime import date
from math import isfinite, log10

START = date(2036, 1, 1)
END = date(2036, 12, 31)
POWERED_PHASES = ("takeoff", "climb", "cruise")


@dataclass(frozen=True)
class CabinInterval:
    original_cruise_start_s: int
    duration_s: int
    measured_dba: float


@dataclass(frozen=True)
class Cabin:
    independent_and_calibrated: bool
    original_row_points_occupied: bool
    standard_ventilation: bool
    headphones_used: bool
    same_original_start_s: int
    rows: tuple[tuple[CabinInterval, ...], ...]


def cabin_scope(cabin):
    levels = []
    if len(cabin.rows) != 3 or not (
        cabin.independent_and_calibrated and cabin.original_row_points_occupied
        and cabin.standard_ventilation and not cabin.headphones_used
    ):
        return {"same_20_minute_occupied_measurement":False,"max_cruise_row_laeq_dba":None,"all_rows_55_dba_or_lower":False}
    for original in cabin.rows:
        elapsed = 0
        exposure = 0
        for interval in original:
            if (interval.original_cruise_start_s != cabin.same_original_start_s+elapsed
                or interval.duration_s <= 0 or not isfinite(interval.measured_dba)):
                break
            exposure += interval.duration_s*10**(interval.measured_dba/10)
            elapsed += interval.duration_s
        else:
            if elapsed == 1200:
                levels.append(10*log10(exposure/elapsed))
    complete = len(levels) == 3
    return {
        "same_20_minute_occupied_measurement":complete,
        "max_cruise_row_laeq_dba":round(max(levels),6) if complete else None,
        "all_rows_55_dba_or_lower":complete and max(levels)<=55.0,
    }


@dataclass(frozen=True)
class Leg:
    original_leg_id: str
    operational_date: date
    approved_model: str
    original_airframe: str
    correct_design_and_normal_ifr_authority: bool
    seat_count: int
    certified_mtow_lb: int
    origin: str
    destination: str
    normal_ordinary_domestic_ifr_passenger: bool
    stand_to_stand: bool
    proved_dispatch_reserve_and_normal_turnaround: bool
    distance_nm: int
    passengers: int
    passenger_and_bag_load_kg: float
    energy_architecture: str
    onboard_combustion: bool
    approval_supports_ducted_fan_thrust_measurement: bool
    original_phase_minima_electric_thrust_share: tuple[float, ...]
    routine_direct_propulsive_turbine_thrust: bool
    onboard_pilot_station_or_controls: bool
    acoustic: Cabin


def qualifies_electric(leg):
    return (
        leg.approval_supports_ducted_fan_thrust_measurement
        and len(leg.original_phase_minima_electric_thrust_share) == len(POWERED_PHASES)
        and all(.95<=fraction<=1 for fraction in leg.original_phase_minima_electric_thrust_share)
        and not leg.routine_direct_propulsive_turbine_thrust
    )


def study_scope(legs):
    if len({leg.original_leg_id for leg in legs})!=len(legs):
        raise ValueError("Duplicate original mission identities cannot count as additional trips")
    normal = [
        leg for leg in legs if START<=leg.operational_date<=END and leg.correct_design_and_normal_ifr_authority
        and leg.seat_count>=9 and leg.certified_mtow_lb>=30000 and leg.origin!=leg.destination
        and leg.normal_ordinary_domestic_ifr_passenger and leg.proved_dispatch_reserve_and_normal_turnaround
    ]

    def qualified(label, distance=500, *, interior=True, joint=False):
        by_model = {}
        for row in normal:
            if label != "conventional" and not qualifies_electric(row):
                continue
            if label == "conventional" and row.energy_architecture!="conventional":
                continue
            if label == "battery" and row.energy_architecture!="battery":
                continue
            if label == "no_combustion" and row.onboard_combustion:
                continue
            if interior and not cabin_scope(row.acoustic)["all_rows_55_dba_or_lower"]:
                continue
            if joint and (row.onboard_pilot_station_or_controls or not row.stand_to_stand):
                continue
            by_model.setdefault(row.approved_model,[]).append(row)
        return any(
            len(rows)>=50 and len({r.original_airframe for r in rows})>=2
            and sum(r.distance_nm>=distance and r.passengers>=6
                    and r.passenger_and_bag_load_kg>=r.passengers*100 for r in rows)>=10
            and (not joint or len({a for r in rows for a in (r.origin,r.destination)})>=3)
            for rows in by_model.values()
        )

    return {
        "original_normal_dispatch_records":len(normal),
        "electric_service_500_before_acoustic_gate":qualified("electric",interior=False),
        "verified_electric_500_and_quiet":qualified("electric"),
        "verified_electric_1000_and_quiet":qualified("electric",1000),
        "verified_electric_1500_and_quiet":qualified("electric",1500),
        "verified_battery_500_and_quiet":qualified("battery"),
        "verified_no_combustion_500_and_quiet":qualified("no_combustion"),
        "verified_same_e110_airframes_and_legs":qualified("electric",joint=True),
        "matched_verified_conventional_quiet_aircraft":qualified("conventional"),
    }


def examples():
    quiet = Cabin(True,True,True,False,300,(
        (CabinInterval(300,1200,54.0),),(CabinInterval(300,1200,54.7),),
        (CabinInterval(300,600,54.0),CabinInterval(900,600,55.0)),
    ))
    uneven = replace(quiet,rows=(*quiet.rows[:2],(CabinInterval(300,600,53),CabinInterval(900,600,57))))
    shifted = replace(quiet,rows=(*quiet.rows[:2],(CabinInterval(310,1200,54),)))
    airports=("A","B","C")
    legs=tuple(Leg(str(i),date(2036,6,16),"qualified derivative","N1" if i%2 else "N2",True,9,32000,
                   airports[i%3],airports[(i+1)%3],True,True,True,1050 if i%5==0 else 330,6,600,
                   "series_turbine",True,True,(.96,.95,.99),False,False,quiet) for i in range(55))
    return {
        "cabin":{
            "same_original_twenty_minutes":cabin_scope(quiet),
            "arithmetic_55_but_integrated_energy_above_55":cabin_scope(uneven),
            "same_length_but_different_row_window":cabin_scope(shifted),
            "headset_abatement":cabin_scope(replace(quiet,headphones_used=True)),
        },
        "service":{
            "series_generator_thrust_passes_but_source_combusts":study_scope(legs),
            "one_qualifying_phase_below_95pct":study_scope(tuple(
                replace(r,original_phase_minima_electric_thrust_share=(.99,.94,1)) for r in legs)),
            "routine_direct_turbine_thrust":study_scope(tuple(replace(r,routine_direct_propulsive_turbine_thrust=True) for r in legs)),
            "long_legs_with_undersized_original_payload":study_scope(tuple(replace(r,passenger_and_bag_load_kg=560) for r in legs)),
            "aircraft_approved_without_exact_reserve_proof":study_scope(tuple(
                replace(r,proved_dispatch_reserve_and_normal_turnaround=False) for r in legs)),
            "national_capabilities_on_different_original_aircraft":study_scope(
                tuple(replace(r,onboard_pilot_station_or_controls=True) for r in legs) + tuple(
                    replace(r,original_leg_id="other"+r.original_leg_id, approved_model="other turbine aircraft",
                            energy_architecture="conventional",original_airframe="other"+r.original_airframe,
                            approval_supports_ducted_fan_thrust_measurement=False)
                    for r in legs
                )),
            "same_propulsion_service_with_retained_onboard_controls":study_scope(tuple(
                replace(r,onboard_pilot_station_or_controls=True) for r in legs)),
            "verified_noncombusting_battery_claim":study_scope(tuple(
                replace(r,energy_architecture="battery",onboard_combustion=False) for r in legs)),
            "quiet_airplane_with_conventional_thrust":study_scope(tuple(
                replace(r,energy_architecture="conventional",approval_supports_ducted_fan_thrust_measurement=False) for r in legs)),
        }
    }
