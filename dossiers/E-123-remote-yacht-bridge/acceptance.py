"""Score actual berth-to-berth authority, bridge occupancy and motion control."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Yacht:
    hull: str
    owner_group: str
    length_m: float
    private_classed_flag_approved_motor_yacht: bool


@dataclass(frozen=True)
class Passage:
    passage: str
    hull: str
    release_date: date
    depart_port: str
    arrive_port: str
    has_us_port: bool
    distance_nmi: float
    elapsed_release_to_secure_seconds: int
    verified_invited_nonpaying_guests: int | None
    ordinary_mode_approved_both_ports: bool | None
    completed: bool


@dataclass(frozen=True)
class Watch:
    location: str
    named_role_holder: str
    qualification_and_ordinary_authority_verified: bool
    approved_remote_centre: str = ""


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    value: object


def align(streams, elapsed):
    """Yield intersections of independent streams on a UTC-normalized clock."""
    ordered = []
    endpoints = {0, elapsed}
    for stream in streams:
        intervals = sorted(stream, key=lambda r: r.start)
        previous = 0
        for span in intervals:
            if not previous <= span.start < span.end <= elapsed:
                raise ValueError("A stream overlaps or extends beyond the original passage")
            endpoints.update((span.start, span.end))
            previous = span.end
        ordered.append(intervals)
    indices = [0] * len(ordered)
    points = sorted(endpoints)
    for start, end in zip(points, points[1:]):
        status = []
        for i, spans in enumerate(ordered):
            while indices[i] < len(spans) and spans[indices[i]].end <= start:
                indices[i] += 1
            try:
                row = spans[indices[i]]
            except IndexError:
                status.append(None)
            else:
                status.append(row.value if row.start <= start and end <= row.end else None)
        yield end - start, status


def passage_watch(passage, logs):
    length = passage.elapsed_release_to_secure_seconds
    if length <= 0 or len(logs) != 5:
        raise ValueError("Five matched streams must fit a positive release-to-secure clock")
    remote = direct = autonomous = unknown = compulsory = outside_remote = 0
    local_ready = True
    any_fallback = False
    onboard = assisted_onboard = 0
    for duration, (watch, occupant, control, local_phase, riding_fallback) in align(logs, length):
        if None in (watch, occupant, control, local_phase, riding_fallback):
            unknown += duration
            continue
        if watch.location not in {"ashore", "aboard", "unassigned"} or control not in {
            "onboard_autonomy", "remote_manual", "local_with_aids", "local_manual"
        }:
            raise ValueError("Unknown watch location or control mode")
        any_fallback |= riding_fallback
        if local_phase:
            compulsory += duration
            local_ready &= (
                watch.location == "aboard" and bool(watch.named_role_holder) and
                watch.qualification_and_ordinary_authority_verified and occupant
            )
        if watch.location == "aboard" and bool(watch.named_role_holder) and watch.qualification_and_ordinary_authority_verified and occupant:
            onboard += duration
            if control in {"local_with_aids", "onboard_autonomy"}:
                assisted_onboard += duration
        if (
            watch.location == "ashore" and bool(watch.named_role_holder and watch.approved_remote_centre)
            and watch.qualification_and_ordinary_authority_verified and not occupant
            and control in {"onboard_autonomy", "remote_manual"}
        ):
            remote += duration
            direct += duration if control == "remote_manual" else 0
            autonomous += duration if control == "onboard_autonomy" else 0
            outside_remote += duration if not local_phase else 0
    return {
        "berth_to_berth_seconds": length,
        "credited_shore_watch": remote,
        "credited_direct_shore_control": direct,
        "credited_onboard_autonomy_under_shore_watch": autonomous,
        "shore_direct_share_of_total_passage": direct / length if not unknown else None,
        "shore_direct_share_of_credited_shore_watch": direct / remote if remote and not unknown else None,
        "noncompulsory_time_with_shore_watch": outside_remote,
        "actually_compulsory_local_seconds": compulsory,
        "missing_evidence_seconds": unknown,
        "main_passage": None if unknown else remote * 100 >= 95 * length,
        "strict_passage": None if unknown else remote == length and not any_fallback,
        "open_water_only_passage": None if unknown else (
            0 < compulsory < length and local_ready and 10 * outside_remote >= 9 * (length - compulsory)
        ),
        "ordinary_onboard_watch_with_aids_passage": None if unknown else onboard == length and assisted_onboard > 0,
    }


def passage_program(rows, require_us):
    return (
        len(rows) >= 10 and len({port for r in rows for port in (r.depart_port, r.arrive_port)}) >= 2
        and (not require_us or any(r.has_us_port for r in rows))
        and sum(r.verified_invited_nonpaying_guests >= 10 for r in rows) >= 6
    )


def score(yachts, passages, logs, *, source_complete):
    vessels = {r.hull: r for r in yachts}
    if len(vessels) != len(yachts) or len({r.passage for r in passages}) != len(passages):
        raise ValueError("Duplicate canonical physical hull or actual passage")
    uncertain = not source_complete
    variants = ("main", "strict", "open_water_only", "ordinary_onboard_watch_with_aids")
    accepted = {k: defaultdict(list) for k in variants}
    assessments = {}
    excluded = 0
    for r in passages:
        hull = vessels.get(r.hull)
        if hull is None:
            raise ValueError("Passage cannot be linked to a known hull")
        if (r.release_date.year != 2036 or not hull.private_classed_flag_approved_motor_yacht
                or not 160 <= hull.length_m <= 200):
            continue
        if not r.completed or r.distance_nmi < 50 or r.ordinary_mode_approved_both_ports is False:
            excluded += 1
            continue
        if (r.ordinary_mode_approved_both_ports is None or r.verified_invited_nonpaying_guests is None
                or r.passage not in logs or not r.depart_port or not r.arrive_port):
            uncertain = True
            continue
        watch = passage_watch(r, logs[r.passage])
        assessments[r.passage] = watch
        for k, id_by_hull in accepted.items():
            result = watch[f"{k}_passage"]
            if result is None:
                uncertain = True
            elif result:
                id_by_hull[r.hull].append(r)
    matched = {k: {h for h, rows in scoped.items() if passage_program(rows, True)} for k, scoped in accepted.items()}
    worldwide = {h for h, rows in accepted["main"].items() if passage_program(rows, False)}
    def outcome(success):
        return True if success else None if uncertain else False
    owners = {vessels[h].owner_group for h in matched["main"] if vessels[h].owner_group}
    possible_unknown_owner = len(matched["main"]) >= 2 and any(not vessels[h].owner_group for h in matched["main"])
    return {
        **{f"us_{k}": outcome(v) for k, v in matched.items()},
        "global_main": outcome(worldwide),
        "two_independent_us_owners": True if len(owners) >= 2 else None if possible_unknown_owner else outcome(False),
        "qualifying_us_main_hulls": sorted(matched["main"]),
        "passages_rejected_before_log_scoring": excluded,
        "watch_assessment_by_passage": assessments,
    }
