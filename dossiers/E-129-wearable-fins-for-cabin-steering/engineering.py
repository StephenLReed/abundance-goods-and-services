"""Compare constant-force translation, paired drag, and cabin disturbance scales."""

from itertools import product
from math import acosh, atan, exp, log, pi, sqrt
from pathlib import Path

SOURCE=Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/cabin-steering-fins")
BODY_CDA=0.60
POWER_FRACTION=0.45
AREAS=(("bare_hands",.027,.013),("fan_gloves",.080,.018),("gloves_and_short_foot_fins",.170,.034))


def distance_time(distance,force,mass,density):
    drag=density*BODY_CDA/2
    return mass*acosh(exp(distance*drag/mass))/sqrt(force*drag)


def stop_time(distance,force,mass,density):
    drag=density*BODY_CDA/2
    scale=distance*drag/mass
    accel_dist=mass*log((exp(2*scale)+1)/2)/(2*drag)
    brake=mass*atan(sqrt(1-exp(-2*accel_dist*drag/mass)))/sqrt(force*drag)
    return distance_time(accel_dist,force,mass,density)+brake


def drag_strokes():
    for (mode, power_cda, return_cda), speed, mass, rho in product(AREAS,(1.5,2.5,3.5),(60,80,110),(1.0,1.12,1.225)):
        inverse=1-POWER_FRACTION
        reverse_speed=speed*POWER_FRACTION/inverse
        newtons=0.5*rho*(power_cda*speed**2*POWER_FRACTION-return_cda*inverse*reverse_speed**2)
        yield {"mode":mode,"stroke_speed_mps":speed,"total_mass_kg":mass,"air_density_kg_m3":rho,
               "assumed_power_cd_area_m2":power_cda,"assumed_return_cd_area_m2":return_cda,"net_axial_force_n":round(newtons,6),
               "seconds_to_one_m_while_drifting":round(distance_time(1,newtons,mass,rho),2),
               "seconds_to_8p5m_while_drifting":round(distance_time(8.5,newtons,mass,rho),2),
               "seconds_to_8p5m_and_stop":round(stop_time(8.5,newtons,mass,rho),2)}


def required():
    for d,t,mass,rho in ((d,t,mass,rho) for (d,t),mass,rho in product(((1,30),(8.5,45),(8.5,60),(8.5,90)),(60,80,110),(1.0,1.12,1.225))):
        drift=(distance_time(d,1,mass,rho)/t)**2
        stop=(stop_time(d,1,mass,rho)/t)**2
        yield {"required_distance_m":d,"seconds":t,"mass_kg":mass,"density_kg_m3":rho,
               "force_n_while_arriving_in_motion":round(drift,6),"force_n_for_active_terminal_stop":round(stop,6),
               "bare_force_needed_if_exact_four_times_larger_to_arrive":round(drift/4,6),
               "bare_force_needed_if_exact_four_times_larger_to_stop":round(stop/4,6)}


def disturbances():
    for airflow,g,seconds in product((0,0.1,0.3,0.6),(0,1e-5,1e-4),(30,90)):
        cabin_drag=0.5*1.12*BODY_CDA*airflow**2
        bias=0.5*g*9.80665*seconds**2
        yield {"airflow_mps":airflow,"equivalent_uniform_air_drag_n_participant_at_rest":round(cabin_drag,6),
               "modeled_constant_residual_acceleration_g":g,"duration_s":seconds,
               "uncompensated_frame_motion_m_before_body_drag":round(bias,6),
               "uncompensated_displacement_at_scored_0p005_mps_initial_axis_speed_m":round(seconds*0.005,5)}


def push_and_rotate():
    for start in (0.2,0.5,1.0):
        drag=0.5*1.12*BODY_CDA
        yield {"comparison":"push_off_then_drift_8p5m","given_units_mps_or_newton_m":start,
               "elapsed_seconds":round(80*(exp(8.5*drag/80)-1)/(drag*start),4)}
    for torque in (0.05,0.1,0.2):
        t=sqrt(2*8*(pi/4)/torque)
        yield {"comparison":"rotate_45_degrees_and_still_rotate","given_units_mps_or_newton_m":torque,"elapsed_seconds":round(t,4)}
        yield {"comparison":"rotate_45_degrees_and_arrest_rotation","given_units_mps_or_newton_m":torque,"elapsed_seconds":round(t*sqrt(2),4)}


def forecast():
    track=""
    for row in (SOURCE/"CF00-scenarios-replay.txt").read_text().splitlines():
        if not row.strip():
            continue
        if not row.startswith(" "):
            track=row.lower()
        else:
            name,value=row.strip().rsplit(": ",1)
            yield {"source_track":track,"original_outcome":name,"original_probability_pct":float(value.rstrip("%"))}
