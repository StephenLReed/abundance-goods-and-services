"""Score skier transport by passenger, local dated winter season and independent lift."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta


@dataclass(frozen=True)
class Resort:
    resort: str
    physical_resort: str
    us_and_publicly_accessible: bool


@dataclass(frozen=True)
class Movement:
    leg: str
    resort: str
    winter_season: str
    arrival: datetime
    mode: str
    rise_metres: float
    both_terminal_operations_and_actual_authority_verified: bool | None
    completes_upland_ski_connection: bool
    vertical_or_near_vertical: bool
    pilot_aboard: bool
    continuous_tactical_remote_piloting: bool
    completed: bool
    sellable_seats_with_gear: int


@dataclass(frozen=True)
class Boarding:
    passenger_leg: str
    assigned_uplift_leg: str
    paid_regular_service_or_documented_paid_package: bool
    passenger_physically_boarded_and_completed: bool
    attached_gear_or_leg_qualified_for_its_approved_carriage: bool


@dataclass(frozen=True)
class ChairDay:
    chair: str
    resort: str
    winter_season: str
    day: date
    conventional_operating_chair_paid_passenger_use_proved: bool
    site_specific_original_installation_date: date | None
    same_historic_installation_or_proved_faithful_reconstruction: bool | None


def has_throughput(arrivals):
    daily = defaultdict(list)
    for moment in arrivals:
        daily[moment.date()].append(moment)
    days = []
    for day, stamps in daily.items():
        stamps.sort()
        if any(end - start < timedelta(hours=2) for start, end in zip(stamps, stamps[599:])):
            days.append(day)
    return days


def heritage(row):
    original = row.site_specific_original_installation_date
    if original is None or not row.same_historic_installation_or_proved_faithful_reconstruction:
        return False
    age = row.day.year - original.year
    past_anniversary = (row.day.month, row.day.day) >= (original.month, original.day)
    return age > 25 or age == 25 and past_anniversary


def count(airport_sites, legs, boardings, chairs, *, source_complete):
    fields = {x.resort: x for x in airport_sites}
    movements = {x.leg: x for x in legs}
    if not (len(fields) == len(airport_sites) and len(movements) == len(legs)
            and len({x.passenger_leg for x in boardings}) == len(boardings)):
        raise ValueError("Use one canonical site, movement and completed passenger leg")
    passengers = defaultdict(list)
    for b in boardings:
        leg = movements.get(b.assigned_uplift_leg)
        if leg is None:
            raise ValueError("Unknown completed movement for sale record")
        if b.passenger_physically_boarded_and_completed:
            passengers[leg.leg].append(b)
    states = defaultdict(list)
    rejects = 0
    uncertainty = not source_complete
    for leg in legs:
        resort = fields.get(leg.resort)
        if resort is None or not resort.physical_resort or not leg.winter_season:
            raise ValueError("Each movement needs a physical resort and dated winter season")
        if len(passengers[leg.leg]) > leg.sellable_seats_with_gear:
            raise ValueError("Paid and unpaid occupants exceed the verified usable cabin or lift places")
        if (leg.arrival.year != 2036 or not resort.us_and_publicly_accessible):
            continue
        if leg.mode not in {"autonomous_cabin", "piloted_cabin", "conventional_ropeway", "external_sling", "unscored"}:
            raise ValueError("Unrecognized uphill service architecture")
        if (not leg.completed or leg.rise_metres < 300 or not leg.completes_upland_ski_connection
                or leg.mode == "unscored"):
            rejects += 1
            continue
        if leg.both_terminal_operations_and_actual_authority_verified is None:
            uncertainty = True
            continue
        if not leg.both_terminal_operations_and_actual_authority_verified:
            rejects += 1
            continue
        if leg.mode != "conventional_ropeway" and not leg.vertical_or_near_vertical:
            rejects += 1
            continue
        if leg.mode == "autonomous_cabin" and (leg.pilot_aboard or leg.continuous_tactical_remote_piloting):
            rejects += 1
            continue
        if leg.mode == "piloted_cabin" and not leg.pilot_aboard:
            rejects += 1
            continue
        paid = sum(b.paid_regular_service_or_documented_paid_package and b.attached_gear_or_leg_qualified_for_its_approved_carriage
                   for b in passengers[leg.leg])
        states[leg.mode, resort.physical_resort, leg.winter_season].extend([leg.arrival] * paid)

    chairs_paid = defaultdict(set)
    chairs_heritage = defaultdict(set)
    chairs_possibly_heritage = defaultdict(set)
    for r in chairs:
        resort = fields.get(r.resort)
        if resort is None:
            raise ValueError("Unknown chairlift resort")
        if r.day.year != 2036 or not resort.us_and_publicly_accessible or not r.conventional_operating_chair_paid_passenger_use_proved:
            continue
        key = (resort.physical_resort, r.winter_season, r.chair)
        chairs_paid[key].add(r.day)
        if heritage(r):
            chairs_heritage[key].add(r.day)
            chairs_possibly_heritage[key].add(r.day)
        elif r.site_specific_original_installation_date is None or r.same_historic_installation_or_proved_faithful_reconstruction is None:
            chairs_possibly_heritage[key].add(r.day)

    def chair_pairs(records):
        return {(site, winter) for (site, winter, chair), days in records.items() if len(days) >= 10}

    active = defaultdict(set)
    stats = {}
    high_capacity = set()
    for (mode, site, season), times in states.items():
        days = {t.date() for t in times}
        qualifying = len(times) >= 1000 and len(days) >= 20
        rapid = has_throughput(times)
        stats[mode, site, season] = {"paid_passenger_legs": len(times), "qualifying_days": len(days),
                                     "days_at_300_per_hour_for_two_hours": len(rapid)}
        if qualifying:
            active[mode].add((site, season))
            if mode == "autonomous_cabin" and len(rapid) >= 2:
                high_capacity.add(site)
    qualifying_auto = active["autonomous_cabin"]
    main = len({s for s, _ in qualifying_auto}) >= 2

    def result(value):
        return True if value else None if uncertainty else False

    return {
        "one_autonomous_resort": result(qualifying_auto),
        "two_autonomous_resorts": result(main),
        "two_with_conventional_chair_at_one_participant": result(main and qualifying_auto & chair_pairs(chairs_paid)),
        "two_with_heritage_chair_at_one_participant": (
            True if main and qualifying_auto & chair_pairs(chairs_heritage) else
            None if main and qualifying_auto & chair_pairs(chairs_possibly_heritage) else result(False)
        ),
        "both_at_300_per_hour": result(len(high_capacity) >= 2),
        "two_piloted_cabin_comparator": result(len({s for s, _ in active["piloted_cabin"]}) >= 2),
        "two_conventional_ropeway_comparator": result(len({s for s, _ in active["conventional_ropeway"]}) >= 2),
        "two_external_sling_separate_scope": result(len({s for s, _ in active["external_sling"]}) >= 2),
        "scope_by_physical_resort_and_season": stats,
        "aborted_or_ineligible_movement_count": rejects,
    }
