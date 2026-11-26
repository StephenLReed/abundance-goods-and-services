"""Replay the weekly person-level definition and illustrative mechanical bounds."""

from collections import Counter
from dataclasses import dataclass, replace
from math import expm1, log, sqrt


@dataclass(frozen=True)
class Session:
    week: int
    booking: str
    minutes: int = 60
    planned: bool = True
    completed: bool = True
    coaching: str = ""
    protection: str = ""
    armed_for_set: bool = True
    approved_envelope: bool = True


def classify(events):
    sessions = {}
    for event in events:
        key = (event.week, event.booking)
        if key in sessions and sessions[key] != event:
            raise ValueError(f"Conflicting duplicate requires adjudication: {key}")
        sessions[key] = event
    weeks = {i: [] for i in range(1, 13)}
    for event in sessions.values():
        if event.week in weeks and event.planned and event.completed and 50 <= event.minutes <= 70:
            weeks[event.week].append(event)

    results = Counter()
    for records in weeks.values():
        if len(records) < 3:
            continue
        results["schedule"] += 1
        if len(records) >= 4:
            results["four_sessions"] += 1
        if sum(e.coaching == "measured_personal_response" for e in records) < 2:
            continue
        results["adaptive"] += 1
        allowed = {e.protection for e in records if e.armed_for_set and e.approved_envelope}
        if allowed & {"controlled_resistance", "free_load_recovery"}:
            results["assisted"] += 1
            results["four_with_assistance"] += len(records) >= 4
        if "free_load_recovery" in allowed:
            results["free"] += 1
        if "human_or_passive" in allowed:
            results["conventional"] += 1
    return results


def weekly_sessions(weeks, *, count=3, coaching=True, mode="controlled_resistance"):
    for week in weeks:
        for i in range(count):
            protection = mode if i == 0 else ""
            cue = "measured_personal_response" if i < 2 and coaching else ""
            yield Session(week, str(i), coaching=cue, protection=protection)


def weekly_controls():
    regular = list(weekly_sessions(range(1, 10)))
    free = list(weekly_sessions(range(1, 11), count=4, mode="free_load_recovery"))
    mixed = [replace(e,protection="human_or_passive") if e.booking=="2" else e for e in free]
    passive = list(weekly_sessions(range(1, 13),mode="human_or_passive"))
    late = list(weekly_sessions(range(1, 9))) + list(weekly_sessions(range(9, 13), mode=""))
    mismatched = list(weekly_sessions(range(1, 8))) + list(weekly_sessions(range(8,10), mode=""))
    mismatched += list(weekly_sessions(range(10,13),coaching=False))
    short = [replace(e,minutes=49) if e.booking=="2" else e for e in regular]
    long = [replace(e,minutes=71) if e.booking=="2" else e for e in regular]
    within_inclusive = [replace(e,minutes=50+10*int(e.booking)) for e in regular]
    unplanned = [replace(e,planned=False) if e.booking=="0" else e for e in regular]
    outside_window = list(weekly_sessions(range(0,9)))
    lost_protection = [replace(e,armed_for_set=False) if e.week==9 else e for e in regular]
    bad_configuration = [replace(e,approved_envelope=False) if e.week>=9 else e for e in regular]
    generic = [replace(e,coaching="generic") for e in regular]
    unfinished = [replace(e,completed=False) if e.booking=="2" else e for e in regular]
    four_different = list(weekly_sessions(range(1,9),count=4))
    four_different += list(weekly_sessions(range(9,11)))+list(weekly_sessions(range(11,13),count=4,mode=""))
    return {
        "qualified_nine":regular,
        "duplicate_source":regular+regular,
        "qualified_independent_free_load":free,
        "qualified_free_and_conventional":mixed,
        "conventional_only":passive,
        "insufficient_spotting_weeks":late,
        "same_week_required":mismatched,
        "short_session":short,
        "long_session":long,
        "inclusive_session_limits":within_inclusive,
        "unplanned_session":unplanned,
        "outside_sampling_window":outside_window,
        "unarmed_mid_set":lost_protection,
        "out_of_scope_configuration":bad_configuration,
        "generic_content":generic,
        "incomplete_session":unfinished,
        "four_sessions_different_weeks":four_different,
    }


def weekly_rows():
    scores = ("schedule","adaptive","assisted","free","conventional","four_sessions","four_with_assistance")
    for label, events in weekly_controls().items():
        result = classify(events)
        yield {
            "case":label, "record_count":len(events),
            **{f"{field}_weeks":result[field] for field in scores},
            **{f"{field}_gate":result[field]>=9 for field in scores},
        }


def mechanics_rows():
    g = 9.81
    for name, mass, velocity, drop, stroke in (
        ("lighter_stall",50,0,.10,.08),
        ("reference_drop",100,0,.10,.08),
        ("moving_load",100,1,.10,.08),
        ("short_stop_stroke",100,1,.10,.03),
        ("heavier_moving_load",180,1,.10,.06),
    ):
        support_velocity = sqrt(velocity**2+2*g*drop)
        elapsed = 2*drop/(velocity+support_velocity)
        kinetic = mass*support_velocity**2/2
        mean_force = mass*g+kinetic/stroke
        yield {"case":name,"mass_kg":mass,"entry_speed_m_s":velocity,"unsupported_travel_m":drop,
               "stopping_travel_m":stroke,"time_to_first_support_ms":round(1000*elapsed,3),
               "kinetic_energy_at_support_j":round(kinetic,2),"ideal_mean_upward_force_n":round(mean_force,2)}


def zero_failure_rows():
    for trials in (1000,10000,100000,3000000,30000000):
        upper = -expm1(log(.05)/trials)
        yield {"independent_representative_trials":trials,"observed_failures":0,
               "one_sided_95_percent_upper_failures_per_million":round(1e6*upper,6)}
