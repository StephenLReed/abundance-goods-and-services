"""Audit movement, booking and same-day outcomes on their original denominators."""

from dataclasses import dataclass
from datetime import date
from math import ceil, isfinite
from statistics import median

START = date(2035, 10, 1)
END = date(2036, 9, 30)
DIRECTIONS = ("out", "back")


@dataclass(frozen=True)
class Movement:
    original_id: str
    service_day: date
    season: str
    direction: str
    ordinary_paid_authorized_occupied: bool
    onboard_pilot: bool
    tactical_control_aboard: bool
    routinely_remote_steered: bool
    airborne_minutes: float
    pad_minutes: float


@dataclass(frozen=True)
class Request:
    original_id: str
    requested_service_day: date
    booking_day: date
    season: str
    eligible_same_day: bool
    accepted: bool
    completed_paid_independent_booking: bool
    outward_id: str
    return_id: str
    actual_destination_and_origin_return_booked_day: bool
    usable_hours: float
    elapsed_from_pickup_release_hours: float
    ground_only_recovery: bool


def qualifies(distance, movements, requests, *, autonomous=True, pad_median=False):
    if not 98 <= distance <= 102 or len({m.original_id for m in movements}) != len(movements):
        return False
    if len({r.original_id for r in requests}) != len(requests):
        return False
    valid = {m.original_id: m for m in movements if START <= m.service_day <= END
             and m.ordinary_paid_authorized_occupied and not m.routinely_remote_steered
             and (m.tactical_control_aboard and not m.onboard_pilot if autonomous else m.onboard_pilot)
             and isfinite(m.airborne_minutes) and isfinite(m.pad_minutes) and 0 < m.airborne_minutes <= m.pad_minutes}
    population = tuple(r for r in requests if START <= r.requested_service_day <= END and r.eligible_same_day)
    accepted = tuple(r for r in population if r.accepted)

    def bookings_match(request):
        out, back = valid.get(request.outward_id), valid.get(request.return_id)
        return (out is not None and back is not None and out.direction == "out" and back.direction == "back"
                and out.service_day == back.service_day == request.requested_service_day
                and out.season == back.season == request.season)

    paid = tuple(r for r in accepted if r.completed_paid_independent_booking and bookings_match(r))
    if len(paid) < 100:
        return False
    linked_ids = {key for req in paid for key in (req.outward_id, req.return_id)}
    linked = [valid[key] for key in linked_ids]
    seasons = {season for season in {m.season for m in linked}
               if all(sum(m.season == season and m.direction == direction for m in linked) >= 20
                      for direction in DIRECTIONS)}
    if len(seasons) < 2:
        return False
    for direction in DIRECTIONS:
        cohort = [m for m in linked if m.direction == direction]
        ordered = sorted(m.airborne_minutes for m in cohort)
        if median(ordered) > 25 or ordered[ceil(.9 * len(ordered)) - 1] > 32:
            return False
        if pad_median and median(m.pad_minutes for m in cohort) > 25:
            return False

    def completed_itinerary(request):
        return (request.actual_destination_and_origin_return_booked_day and not request.ground_only_recovery
                and request.usable_hours >= 4 and 4 <= request.elapsed_from_pickup_release_hours <= 12
                and request.elapsed_from_pickup_release_hours >= request.usable_hours and bookings_match(request))

    if sum(completed_itinerary(r) for r in accepted) < .8 * len(accepted):
        return False
    day_of = tuple(r for r in population if r.requested_service_day == r.booking_day)
    same_day = tuple(r for r in day_of if r.accepted)
    if len(same_day) < 30 or sum(completed_itinerary(r) for r in same_day) < .8 * len(same_day):
        return False
    return all(sum(r.season == season for r in same_day) >= max(10, .5 * sum(r.season == season for r in day_of))
               for season in seasons)
