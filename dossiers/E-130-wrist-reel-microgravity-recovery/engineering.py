"""Illustrative force and momentum comparisons for recovery after attachment."""

from itertools import product
from math import sqrt


def approach_sensitivity():
    for body, distance, force, stop_space in product((60,80,105),(1,2,3),(1,2,5,10),(.03,.1,.3)):
        work=force*distance
        acceleration=force/body
        yield {"illustrative_mass_kg":body,"travel_m":distance,"mean_pull_n":force,"independent_arrest_distance_m":stop_space,
               "unbraked_time_s":round(sqrt(2*distance/acceleration),4),
               "unbraked_terminal_speed_mps":round(sqrt(2*work/body),5),
               "terminal_kinetic_energy_j":round(work,4),
               "mean_net_arrest_force_n_before_peak_or_continued_tension":round(work/stop_space,4)}


def acquisition_sensitivity():
    for tip_mass, speed, drag, body in product((.05,.10,.15),(2,3,4),(.20,.50,2),(60,80,105)):
        energy=tip_mass*speed**2/2
        yield {
            "illustrative_effective_tip_kg":tip_mass,"tip_speed_relative_to_cabin_mps":speed,
            "constant_assumed_payout_resistance_n":drag,"occupant_kg":body,
            "initial_tip_energy_j":round(energy,4),"opposite_initial_wearer_recoil_mm_s":round(1000*tip_mass*speed/body,4),
            "theoretical_payout_length_before_friction_and_catch_details_m":round(energy/drag,4),
        }


def offset_sensitivity():
    for force, offset, inertia in product((2,5,10),(.08,.20,.38),(5,8,12)):
        torque=force*offset
        yield {"illustrative_force_n":force,"com_offset_m":offset,"body_moment_kg_m2":inertia,"time_s":2,
               "torque_nm":round(torque,4),"uncontrolled_rotation_rad_if_geometry_fixes_for_two_seconds":round(2*torque/inertia,4)}


def acceptance_sampling():
    from math import comb
    for probability, event_fraction in product((.55,.70,.80,.90,.98),(0,.1,.3)):
        def valid(p):
            return sum(comb(5,a)*comb(5,b)*p**(a+b)*(1-p)**(10-a-b)
                       for a,b in product(range(3,6),repeat=2) if a+b>=8)
        normal=valid(probability)
        degraded=valid(max(.1,probability-.30))
        yield {"illustrative_independent_success_ordinary":probability,
               "hypothetical_shared_degraded_programme_fraction":event_fraction,
               "probability_of_meeting_sample_floor_independent_ordinary":round(normal,6),
               "probability_with_hypothetical_shared_degradation":round(normal*(1-event_fraction)+degraded*event_fraction,6)}


def forecast():
    from pathlib import Path
    source=Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/wrist-reel-microgravity-recovery/WR00-scenarios-replay.txt")
    track=""
    for row in source.read_text().splitlines():
        if not row.strip():
            continue
        if not row.startswith(" "):
            track=row.lower()
        else:
            label,pct=row.strip().rsplit(": ",1)
            yield {"source_track":track,"original_event":label,"origin_probability_pct":float(pct.rstrip("%"))}
