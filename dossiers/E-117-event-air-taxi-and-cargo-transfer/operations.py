"""Reproduce the approved engineering screens and independent event economics."""

from math import ceil, comb, floor
from pathlib import Path
from runpy import run_path

E113 = Path(__file__).resolve().parent.parent / "E-113-pilotless-passenger-air-taxi" / "operations.py"
UPSTREAM = run_path(str(E113))


def flight_screens():
    for minutes in (90,120,180):
        for seats in (4,5,6):
            for fill in (.64,.8,1):
                visits = ceil(400 / (seats*fill))
                concentrated = max(ceil(320 / (seats*fill)),1)
                for dwell in (6,8):
                    yield {
                        "event_window_min":minutes,"seats_per_aircraft":seats,"seat_fill":fill,
                        "aircraft_visits_for_all_400":visits,"aircraft_visits_for_at_least_80_percent_of_400":concentrated,
                        "reference_90_flight_count_requires_actual_load_distribution":visits>=90,
                        "pad_occupancy_minutes":dwell,"all_arrive_and_return_event_movements_per_hour":round(2*visits*60/minutes,2),
                        "whole_guest_minimum_pads_at_80_percent_occupancy":ceil(visits*dwell/(minutes*.8)),
                        "peak_share_minimum_pads_at_80_percent_occupancy":ceil(concentrated*dwell/(minutes*.8)),
                    }


def reference_energy():
    trip = UPSTREAM["trip_energy"](10)
    cruise_kwh = UPSTREAM["CRUISE_KWH_PER_MILE"]
    reserve = cruise_kwh * (10+UPSTREAM["CRUISE_MPH"]*20/60)+UPSTREAM["HOVER_KW"]/60
    restore = 2*trip/.91
    for kw in (150,300,500):
        for dwell in (6,8):
            charge = 60*restore/kw
            cycle = 2*8 + dwell + 4 + charge
            waves = 1 + floor((120-dwell-12)/cycle)
            last = 12+(waves-1)*cycle
            yield {
                "engineering_reserve_minutes_no_regulatory_credit":20,"mission_kwh_one_way":round(trip,3),
                "round_trip_kwh":round(2*trip,3),"installed_kwh_with_representative_reserve":round((2*trip+reserve)/(.85*.85),2),
                "nominal_charger_kw":kw,"venue_dwell_minutes":dwell,"charge_minutes":round(charge,2),
                "illustrative_single_tail_cycle_minutes":round(cycle,2),"visits_cleared_independent_single_tail":waves,
                "unconstrained_parallel_tails_mean_at_80_percent":ceil(ceil(100/waves)/.8),
                "last_early_tail_arrival_minute":round(last,2),"last_early_tail_final_restore_minute":round(last+dwell+8+charge,2),
                "all_100_restore_energy_mwh":round(restore*100/1000,3),
                "all_100_two_hour_average_grid_mw":round(restore*100/2000,3),
            }


def ready_tail_confidence():
    for needed in (27,34,43,56,100):
        for p in (.8,.9):
            for assigned in range(needed,ceil(needed/.65)+1):
                probability = sum(comb(assigned,k)*p**k*(1-p)**(assigned-k) for k in range(needed,assigned+1))
                if probability>=.95:
                    yield {
                        "ready_tails_needed":needed,"independent_readiness_per_assigned_tail":p,"assigned_for_at_least_95_percent":assigned,
                        "independent_probability_reaches_required_roster":round(probability,6),
                        "after_illustrative_10_percent_common_cause":round(.9*probability,6),
                    }
                    break


def cargo_options():
    for label, payload, unload in (
        ("P2_payload_marketing",8*.45359237,5),("light_cargo_published_envelope",30,6),
        ("Elroy_demonstration_mass",213*.45359237,6),("qualified_if_100_kg_repeated",100,6),
        ("heavier_aircraft_design_sensitivity",227,8),
    ):
        count = max(10,ceil(1000/payload))
        yield {
            "cargo_offer":label,"usable_load_kg_per_leg":round(payload,3),"event_cargo_legs_min_for_scope":count,
            "pad_occupancy_minutes_before_separation":count*unload,
            "min_cargo_legs_due_mass_only":ceil(1000/payload),
        }


def content_manifest():
    for name, crates, weight in (("modular_tables",3,99),("stacked_chairs",4,93),("sound_and_stage",3,106),("accessibility_and_shelter",1,73)):
        yield {
            "equipment":name, "verified_separate_crates":crates,"eligible_equipment_kg_per_crate":weight,"additional_package_mass_per_leg_kg":5,
            "loaded_mass_kg_per_leg":weight+5,
            "delivered_total_kg":crates*weight,"cargo_only_legs_if_one_crate_each":crates,
        }


def surface_options():
    for seats in (40,48,56):
        for fill in (.80,.90):
            inbound = ceil(400/(seats*fill))
            yield {
                "seats_per_vehicle":seats,"assumed_seat_fill":fill,"coach_departures_for_400_including_spare_trip":inbound,
                "peak_surface_coaches_for_320_guests":ceil(320/(seats*fill)),
                "vehicle_bay_minutes_at_8_per_drop":8*inbound,
                "needed_freight_vehicle_trips_if_1200kg_verified_payload":1,
            }


def recurrence():
    for dates in (2,3,4,6):
        for individual in (.70,.80,.90):
            for common in (0,.15,.25):
                score = sum(comb(dates,k)*individual**k*(1-individual)**(dates-k) for k in range(2,dates+1))
                yield {
                    "reserved_dates":dates,"independent_completion_fraction_for_each_date":individual,
                    "probability_common_failure_cancels_whole_group":common,
                    "chance_at_least_two_completed_events":round(score*(1-common),6),
                }
