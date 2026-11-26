"""E-112 synthetic sightline and original private-departure scoring."""
from collections import Counter
from dataclasses import dataclass, replace
from math import ceil, isfinite
from statistics import median

BOOKINGS_REQUIRED = 50


@dataclass(frozen=True)
class Panel:
    clear_area_m2: float
    clear_intervals_deg: tuple[tuple[float, float], ...]
    continuous_transparent_panel: bool


@dataclass(frozen=True)
class Cabin:
    approved_config_id: str
    ordinary_pressurized_passenger_authority: bool
    seats: int
    mtow_lb: int
    berth_approved_at_least_cruise: bool
    independent_eye_position_and_frames_verified: bool
    unobstructed_heading_axis: bool
    active_original_passenger_legs: int
    panels: tuple[Panel, ...]


def visible_intervals(panels):
    intervals = sorted((lo,hi) for panel in panels for lo,hi in panel.clear_intervals_deg)
    combined = []
    for lo,hi in intervals:
        if not (isfinite(lo) and isfinite(hi) and -90 <= lo < hi <= 90):
            raise ValueError("Record distinct actual forward azimuth extents")
        if combined and lo <= combined[-1][1]:
            combined[-1] = combined[-1][0],max(hi,combined[-1][1])
        else:
            combined.append((lo,hi))
    left=sum(max(0,min(hi,0)-lo) for lo,hi in combined if lo<0)
    right=sum(max(0,hi-max(lo,0)) for lo,hi in combined if hi>0)
    center=any(lo<=0<=hi for lo,hi in combined)
    return left,right,center


def cabin_score(cabin):
    left,right,center = visible_intervals(cabin.panels)
    if any(not isfinite(panel.clear_area_m2) or panel.clear_area_m2<=0 for panel in cabin.panels):
        raise ValueError("Use positive, measured clear transparent area for original panels")
    area=sum(panel.clear_area_m2 for panel in cabin.panels)
    base=(cabin.ordinary_pressurized_passenger_authority and cabin.seats>=9 and cabin.mtow_lb>=30000
          and cabin.berth_approved_at_least_cruise and cabin.active_original_passenger_legs>=50)
    visual=(cabin.independent_eye_position_and_frames_verified and cabin.unobstructed_heading_axis and center
            and left>=30 and right>=30 and area>=1)
    contiguous=False
    for panel in cabin.panels:
        if panel.continuous_transparent_panel and panel.clear_area_m2>=1:
            l,r,c=visible_intervals((panel,))
            contiguous|=l>=30 and r>=30 and c
    return {
        "approved_berth_and_original_50_legs":base,"clear_area_m2":round(area,4),
        "total_left_clear_azimuth":round(left,4),"total_right_clear_azimuth":round(right,4),
        "approved_literal_forward_package":base and visual,"contiguous_window_scope":base and visual and contiguous
    }


@dataclass(frozen=True)
class Booking:
    original_id: str
    original_deployed_configuration: str
    origin_airport: str
    ordinary_lawful_private_service: bool
    group_arrival_seconds: int | None
    measured_wheels_off_seconds: int | None
    cancelled_or_deferred: bool
    independent_clock_evidence: bool
    fair_weather_aircraft_ready: bool
    owner_or_compensated_charter: str = "owner"


def booking_score(cabin, airports, preregistered_eligible_bookings):
    original=preregistered_eligible_bookings[:BOOKINGS_REQUIRED]
    counts=Counter(row.origin_airport for row in original)
    coverage=len(original)==BOOKINGS_REQUIRED and len(set(airports))==3 and set(counts)==set(airports)
    if len({row.original_id for row in original})!=len(original):
        raise ValueError("Original bookings must be distinct")

    def eligible_time(row):
        if (row.original_deployed_configuration==cabin.approved_config_id and row.ordinary_lawful_private_service
            and row.independent_clock_evidence and not row.cancelled_or_deferred
            and row.measured_wheels_off_seconds is not None and row.group_arrival_seconds is not None
            and row.measured_wheels_off_seconds>=row.group_arrival_seconds):
            return row.measured_wheels_off_seconds-row.group_arrival_seconds
        return None

    observed=[eligible_time(row) for row in original]
    twenty=sum(seconds is not None and seconds<=1200 for seconds in observed)
    ten=sum(seconds is not None and seconds<=600 for seconds in observed)
    conditional=sorted(seconds for row,seconds in zip(original,observed,strict=True)
                       if seconds is not None and row.fair_weather_aircraft_ready)
    modes=Counter(row.owner_or_compensated_charter for row in original)
    passed=Counter(row.owner_or_compensated_charter for row,seconds in zip(original,observed,strict=True)
                   if seconds is not None and seconds<=1200)
    arrangement=cabin_score(cabin)
    valid=coverage and arrangement["approved_literal_forward_package"]
    return {
        "original_assigned":len(original),"three_airport_scope":coverage,
        "original_clock_started":sum(row.group_arrival_seconds is not None for row in original),
        "original_bookings_le_20_min":twenty,"original_bookings_le_10_min":ten,
        "fair_weather_and_ready_complete_clock_count":len(conditional),
        "fair_weather_and_ready_median_seconds":median(conditional) if conditional else None,
        "fair_weather_and_ready_p90_seconds":conditional[ceil(.90*len(conditional))-1] if conditional else None,
        "original_airport_counts":"|".join(f"{airport}={counts[airport]}" for airport in airports),
        "owner_original_bookings":modes["owner"],"owner_within_20_minutes":passed["owner"],
        "charter_original_bookings":modes["charter"],"charter_within_20_minutes":passed["charter"],
        "joint_20_min":valid and twenty>=40,"joint_10_min":valid and ten>=40,
        "joint_contiguous_20_min":valid and arrangement["contiguous_window_scope"] and twenty>=40
    }


def examples():
    segmented=Cabin("registered_view_plus_berth",True,9,30000,True,True,True,50,(
        Panel(.55,((-35,-8),),True), Panel(.63,((-7,10),(11,37)),False)
    ))
    single=replace(segmented,panels=(Panel(1.15,((-33,34),),True),))
    blocked=replace(segmented,unobstructed_heading_axis=False)
    airports=("A","B","C")
    schedule=tuple(Booking(str(i),segmented.approved_config_id,airports[i%3],True,
                           0 if i<46 else None,600 if i<30 else (1200 if i<40 else 1250),
                           44<=i<46,True,i%3!=0,"owner" if i%2 else "charter") for i in range(50))
    wrong_type=tuple(replace(row,original_deployed_configuration="unregistered alternative") for row in schedule)
    improved_later=replace(schedule[-1],original_id="replacement",group_arrival_seconds=0,measured_wheels_off_seconds=480)
    earlier_bad=(replace(schedule[0],cancelled_or_deferred=True),*schedule[1:],improved_later)
    return {
        "cabin":{
            "qualified_segmented_conjunction":cabin_score(segmented),
            "area_and_angle_with_single_panel":cabin_score(single),
            "centerline_blocked":cabin_score(blocked),
            "both_sides_required":cabin_score(replace(segmented,panels=(Panel(1.15,((-29,49),),True),))),
            "count_overlapping_azimuth_only_once":cabin_score(replace(segmented,panels=(
                Panel(.60,((-26,36),),True),Panel(.60,((-24,32),),True)
            ))),
        },
        "bookings":{
            "forty_of_fifty_counted":booking_score(segmented,airports,schedule),
            "same_measured_result_with_single_panel":booking_score(single,airports,schedule),
            "forty_fast_departures_on_wrong_aircraft":booking_score(segmented,airports,wrong_type),
            "late_success_cannot_replace_an_original_booking":booking_score(segmented,airports,earlier_bad),
            "one_declared_airport_absent":booking_score(segmented,airports,tuple(
                replace(row,origin_airport="B") if row.origin_airport=="C" else row for row in schedule)),
        }
    }
