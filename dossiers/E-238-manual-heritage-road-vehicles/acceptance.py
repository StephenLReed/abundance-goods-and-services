"""Score repeated public or preserve use alongside the original monthly ride cohort."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

START = date(2035, 10, 1)
END = date(2036, 9, 30)
MONTHS = {(2035, m) for m in range(10, 13)} | {(2036, m) for m in range(1, 10)}


@dataclass(frozen=True)
class Ride:
    original_id: str
    msa: str
    day: date
    lawful_completed_paid_passenger_trip: bool
    no_person_assigned_driving_or_fallback: bool
    no_sustained_remote_driving: bool
    independently_verified: bool


@dataclass(frozen=True)
class VehicleDay:
    vehicle_id: str
    ownership_group: str
    msa: str
    day: date
    model_year: int
    pickup: bool
    original_vehicle_and_lawful_manual_control_independently_verified: bool
    public_road: bool


def qualifies(rides, vehicle_days, msa, *, public=True, pickup=False):
    original_rides = tuple(r for r in rides if r.msa == msa and START <= r.day <= END)
    if len({r.original_id for r in original_rides}) != len(original_rides):
        return False
    months = Counter((r.day.year, r.day.month) for r in original_rides
                     if r.lawful_completed_paid_passenger_trip and r.no_person_assigned_driving_or_fallback
                     and r.no_sustained_remote_driving and r.independently_verified)
    if any(months[m] < 100 for m in MONTHS):
        return False
    actual_days = defaultdict(set)
    identity = defaultdict(set)
    for event in vehicle_days:
        if (event.msa == msa and START <= event.day <= END and event.public_road == public
                and event.original_vehicle_and_lawful_manual_control_independently_verified):
            identity[event.vehicle_id].add((event.ownership_group, event.model_year, event.pickup))
            if 2036 - event.model_year >= 50:
                actual_days[event.vehicle_id].add(event.day)
    qualified = {key: next(iter(identity[key])) for key, days in actual_days.items()
                 if len(days) >= 3 and len(identity[key]) == 1}
    return (len(qualified) >= 10 and len({data[0] for data in qualified.values()}) >= 5
            and (not pickup or any(year == 1978 and truck for _, year, truck in qualified.values())))
