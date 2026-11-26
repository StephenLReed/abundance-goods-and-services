"""Compare paired physical experiments and recurring qualified provision."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from math import isfinite
from random import Random
from statistics import mean


@dataclass(frozen=True)
class PairedShort:
    record: str
    participant: str
    direction: int
    observed_on: date
    bare_limb_trace: str
    glove_only_trace: str
    combination_trace: str
    matched_clothing_density_cabin_flow_orientation_cadence_and_initial_motion: bool
    validated_free_flight_no_useful_contact_or_line_tension: bool
    initial_axis_speed_mps_abs_max_over_arms: float
    cabin_frame_acceleration_measured_and_drift_corrected: bool
    residual_30s_displacement_uncertainty_m: float
    time_to_one_m_combined_s: float | None
    time_to_one_m_bare_s: float | None
    combined_signed_end_progress_30s_m: float | None
    bare_signed_end_progress_30s_m: float | None


@dataclass(frozen=True)
class LongMove:
    record: str
    participant: str
    observed_on: date
    observed_actual_or_validated_continuous_free_motion_in_relevant_cabin: bool
    # Residual uncertainty includes measured cabin acceleration and flow.
    start_speed_along_axis_mps: float
    residual_90s_displacement_uncertainty_m: float
    traverse_m: float
    duration_s: float
    occupant_arrested_translation: bool
    occupant_arrested_rotation: bool


@dataclass(frozen=True)
class Impulse:
    record: str
    participant: str
    observed_on: date
    three_arms_matched_actual_cycle_cadence_air_and_conditions: bool
    bare_average_axial_newtons: float
    glove_average_axial_newtons: float
    combined_average_axial_newtons: float
    bare_axial_impulse_per_cycle_ns: float
    glove_axial_impulse_per_cycle_ns: float
    combined_axial_impulse_per_cycle_ns: float


@dataclass(frozen=True)
class Provision:
    flight_or_independently_verified_mission_period: str
    actual_use_on: date
    occupied_spacecraft: bool
    approved_optional_combined_set_present_and_regularly_available: bool
    actual_voluntary_use_for_steering: bool


FIRST_DEADLINE=date(2036,12,31)


def possible_short(row):
    ratio_gain=(
        row.time_to_one_m_bare_s is not None and row.time_to_one_m_bare_s>0
        and row.time_to_one_m_combined_s is not None
        and row.time_to_one_m_combined_s<=0.8*row.time_to_one_m_bare_s
    )
    distance_gain=(
        row.combined_signed_end_progress_30s_m is not None and row.bare_signed_end_progress_30s_m is not None
        and row.combined_signed_end_progress_30s_m-row.bare_signed_end_progress_30s_m>=0.25
    )
    return (
        row.observed_on<=FIRST_DEADLINE and row.direction in {-1,1}
        and len({row.bare_limb_trace,row.glove_only_trace,row.combination_trace})==3
        and all((row.participant,row.bare_limb_trace,row.glove_only_trace,row.combination_trace))
        and row.matched_clothing_density_cabin_flow_orientation_cadence_and_initial_motion
        and row.validated_free_flight_no_useful_contact_or_line_tension
        and 0<=row.initial_axis_speed_mps_abs_max_over_arms<=0.005
        and row.cabin_frame_acceleration_measured_and_drift_corrected
        and 0<=row.residual_30s_displacement_uncertainty_m<=0.20
        and row.time_to_one_m_combined_s is not None and 0<row.time_to_one_m_combined_s<=30
        and (ratio_gain or distance_gain)
    )


def paired_ratio_interval(grouped_people, numerator, denominator):
    if len(grouped_people)<3:
        return None
    random=Random(129)
    draws=[]
    for _ in range(4000):
        sample=random.choices(grouped_people,k=len(grouped_people))
        baseline=sum(row[denominator] for row in sample)
        if baseline>0:
            draws.append(sum(row[numerator] for row in sample)/baseline)
    if len(draws)<3800:
        return None
    draws.sort()
    return tuple(draws[int((len(draws)-1)*q)] for q in (0.025,0.975))


def score(short, long, impulse, periods, *, source_complete):
    for scope in (short,long,impulse):
        if len({r.record for r in scope})!=len(scope):
            raise ValueError("Use distinct canonical experimental observations")
    physical=[trace for t in short for trace in (t.bare_limb_trace,t.glove_only_trace,t.combination_trace) if trace]
    if len(set(physical))!=len(physical):
        raise ValueError("A flight trace cannot support two supposedly independent repetitions")
    bilateral=defaultdict(lambda: defaultdict(int))
    for row in short:
        if possible_short(row):
            bilateral[row.participant][row.direction]+=1
    qualified={p for p,d in bilateral.items() if d[-1]>=2 and d[1]>=2}
    short_success=len(qualified)>=3
    long_eligible=[x for x in long if (
        x.participant in qualified and x.observed_on<=FIRST_DEADLINE
        and x.observed_actual_or_validated_continuous_free_motion_in_relevant_cabin
        and abs(x.start_speed_along_axis_mps)<=0.005 and 0<=x.residual_90s_displacement_uncertainty_m<=0.45
        and x.traverse_m>=8.5 and 0<x.duration_s<=90)]
    provision={x.flight_or_independently_verified_mission_period for x in periods if (
        x.flight_or_independently_verified_mission_period and x.actual_use_on<=FIRST_DEADLINE and x.occupied_spacecraft
        and x.approved_optional_combined_set_present_and_regularly_available and x.actual_voluntary_use_for_steering)}

    # Individual mean forces and impulses avoid giving people with many
    # repeated instrumented cycles disproportionate influence over comparison.
    force_data=defaultdict(list)
    for i in impulse:
        values=(i.bare_average_axial_newtons,i.glove_average_axial_newtons,i.combined_average_axial_newtons,
                i.bare_axial_impulse_per_cycle_ns,i.glove_axial_impulse_per_cycle_ns,i.combined_axial_impulse_per_cycle_ns)
        if (i.participant and i.observed_on<=FIRST_DEADLINE and i.three_arms_matched_actual_cycle_cadence_air_and_conditions
                and all(isfinite(v) for v in values)):
            force_data[i.participant].append(values)
    by_person=[tuple(mean(vals) for vals in zip(*trials)) for trials in force_data.values()]
    aggregate=tuple(mean(values) for values in zip(*by_person))
    gf=aggregate[1]/aggregate[0] if aggregate and aggregate[0]>0 else None
    cf=aggregate[2]/aggregate[0] if aggregate and aggregate[0]>0 else None
    ci=aggregate[5]/aggregate[3] if aggregate and aggregate[3]>0 else None

    def result(ok):
        return True if ok else False if source_complete else None

    return {
        "short_steering":result(short_success),"qualified_subjects_short": sorted(qualified),
        "8p5m_arriving_under_90s":result(short_success and len({x.participant for x in long_eligible})>=2),
        "8p5m_arrival_45_to_90s":result(short_success and len({x.participant for x in long_eligible if x.duration_s>=45})>=2),
        "8p5m_with_terminal_translation_and_rotation_arrest":result(
            short_success and len({x.participant for x in long_eligible if x.occupant_arrested_translation and x.occupant_arrested_rotation})>=2),
        "recurring_approved_flight_provision":result(short_success and len(provision)>=2),
        "qualified_flight_or_mission_periods":sorted(provision),
        "force_participant_means_bare_glove_combined_then_impulse_triplet":aggregate,
        "glove_to_bare_force_ratio":gf,"combined_to_bare_force_ratio":cf,"combined_to_bare_impulse_ratio":ci,
        "combined_to_bare_force_participant_bootstrap_interval":paired_ratio_interval(by_person,2,0),
        "combined_to_bare_impulse_participant_bootstrap_interval":paired_ratio_interval(by_person,5,3),
        "roughly_fourfold_measured_magnitude":(
            3<=cf<=5 if len(by_person)>=3 and cf is not None else None
        ),
    }
