"""Audit matched two-year recreation inventories before claiming net growth."""

from dataclasses import dataclass
from fractions import Fraction
from math import ceil

BASE=(2025,2026)
TARGET=(2035,2036)


@dataclass(frozen=True)
class SiteHistory:
    immutable_site_or_route_id: str
    sector: str
    state: str
    census_division: str
    independently_verified_qualifies_by_year: dict[int,bool | None]
    lower_cost_extension_verified: bool
    performed_labor_extension_verified: bool
    frozen_original_capacity: Fraction


@dataclass(frozen=True)
class MileageBounds:
    baseline_deduplicated_miles_upper: Fraction
    endpoint_deduplicated_miles_lower: Fraction
    actual_same_segments_windows_and_safety_independently_verified: bool


def both_years(row, years):
    values=[row.independently_verified_qualifies_by_year.get(y) for y in years]
    return False if False in values else None if None in values else True


def sector_growth(rows, sector, *, matched_original_national_roster_and_methods_certified, trails_miles=None):
    if sector not in {"surf","trails"}:
        raise ValueError("Select one fixed recreation inventory.")
    items=list(rows)
    identifiers={r.immutable_site_or_route_id for r in items}
    if (len(identifiers)!=len(items) or any(not r.immutable_site_or_route_id or not r.state or not r.census_division
             or r.sector!=sector or r.frozen_original_capacity<0 for r in items)):
        raise ValueError("Deduplicate each original permit, parcel or route and operator transition.")
    old={r.immutable_site_or_route_id:both_years(r,BASE) for r in items}
    new={r.immutable_site_or_route_id:both_years(r,TARGET) for r in items}
    strict_added=[r for r in items if old[r.immutable_site_or_route_id] is False and new[r.immutable_site_or_route_id] is True]
    strict_lost=[r for r in items if old[r.immutable_site_or_route_id] is True and new[r.immutable_site_or_route_id] is False]
    # The conservative upper denominator also retains baseline rows whose operation has not been resolved.
    base_upper=sum(v is not False for v in old.values())
    base_lower=sum(v is True for v in old.values())
    endpoint_lower=sum(v is True for v in new.values())
    endpoint_upper=sum(v is not False for v in new.values())
    lower_net=endpoint_lower-base_upper
    higher_net=endpoint_upper-base_lower
    minimum=max(20,base_upper) if sector=="surf" else max(150,ceil(Fraction(base_upper,4)))
    states={r.state for r in strict_added}
    divisions={r.census_division for r in strict_added}
    if sector=="surf":
        geography=len(states)>=6 and len(divisions)>=4
        miles=None
        miles_ok=True
    else:
        geography=len(states)>=15
        miles=(trails_miles.endpoint_deduplicated_miles_lower-trails_miles.baseline_deduplicated_miles_upper
               if trails_miles and trails_miles.actual_same_segments_windows_and_safety_independently_verified else None)
        miles_ok=miles is not None and miles>=500
    qualified=matched_original_national_roster_and_methods_certified and lower_net>=minimum and geography and miles_ok
    possible_added=[r for r in items if old[r.immutable_site_or_route_id] is not True and new[r.immutable_site_or_route_id] is not False]
    passed_affordable=sum(r.lower_cost_extension_verified for r in strict_added)
    total_potential_capacity=sum(r.frozen_original_capacity for r in possible_added)
    qualifying_capacity=sum(r.frozen_original_capacity for r in strict_added if r.performed_labor_extension_verified)
    affordable=(qualified and bool(possible_added) and 5*passed_affordable>=3*len(possible_added))
    labor=(qualified and all(r.frozen_original_capacity>0 for r in possible_added) and total_potential_capacity>0 and 5*qualifying_capacity>=3*total_potential_capacity)
    return dict(qualifying_net=qualified,net_original_growth_bounds=(lower_net,higher_net),conservative_growth_floor=minimum,
                exact_observed_gross_added=len(strict_added),exact_observed_lost=len(strict_lost),
                unresolved_possible_gross_added=len(possible_added)-len(strict_added),
                least_deduplicated_route_mile_net=miles,affordable_original_growth=affordable,labor_original_growth=labor)


@dataclass(frozen=True)
class SurfYear:
    ordinary_traveling_wave_site_and_prespecified_access_verified: bool
    closest_ocean_public_access_road_miles: Fraction
    original_completed_public_rider_admissions: int
    original_operating_days: int
    original_annual_slots: int
    open_ordinary_nonresort_slots: int
    verified_ordinary_public_slots: int
    available_all_in_75_slots_2026_dollars: int
    permits_water_and_original_bookings_verified: bool

    def qualifies(self):
        ordinary,cheap=self.verified_ordinary_public_slots,self.available_all_in_75_slots_2026_dollars
        if (not 0<=self.open_ordinary_nonresort_slots<=self.original_annual_slots
                or not 0<=cheap<=ordinary<=self.original_annual_slots):
            raise ValueError("Reconcile offered public and low-price slots to the original schedule.")
        return (self.ordinary_traveling_wave_site_and_prespecified_access_verified and self.permits_water_and_original_bookings_verified
                and self.closest_ocean_public_access_road_miles>=50 and self.original_operating_days>=100
                and self.original_completed_public_rider_admissions>=5000 and self.original_annual_slots>0
                and self.open_ordinary_nonresort_slots*4>=self.original_annual_slots)

    def affordable(self):
        return self.qualifies() and self.verified_ordinary_public_slots>0 and (
            self.available_all_in_75_slots_2026_dollars*4>=self.verified_ordinary_public_slots)


@dataclass(frozen=True)
class TrailYear:
    unique_geographically_registered_length_km: Fraction
    prescheduled_condition_audit_windows: int
    original_advertised_route_mile_days: Fraction
    independently_open_usable_authorized_route_mile_days: Fraction
    sampled_ordinary_dates: int
    observed_all_in_10_dollar_or_lower_dates_2026_dollars: int
    permission_funded_stewardship_weather_and_attendance_verified: bool

    def qualifies(self):
        n=self.original_advertised_route_mile_days
        ready=self.independently_open_usable_authorized_route_mile_days
        if not 0<=ready<=n or not 0<=self.observed_all_in_10_dollar_or_lower_dates_2026_dollars<=self.sampled_ordinary_dates:
            raise ValueError("Reconcile original unique route-mile-days and ordinary cost observations.")
        return (self.permission_funded_stewardship_weather_and_attendance_verified and n>0
                and 10*ready>=9*n and self.unique_geographically_registered_length_km>=5
                and self.prescheduled_condition_audit_windows>=4)

    def affordable(self):
        return self.qualifies() and self.sampled_ordinary_dates>0 and (
            self.observed_all_in_10_dollar_or_lower_dates_2026_dollars*5>=4*self.sampled_ordinary_dates)


@dataclass(frozen=True)
class CapacityLaborReview:
    total_reference_hours_per_original_unit: Fraction
    total_new_hours_per_original_unit: Fraction
    reference_real_direct_cost_per_original_unit: Fraction
    new_real_direct_cost_per_original_unit: Fraction
    comparable_scope_availability_and_quality_paid_and_unpaid_hours_verified: bool

    def qualifies(self):
        return (self.comparable_scope_availability_and_quality_paid_and_unpaid_hours_verified
                and self.total_reference_hours_per_original_unit>0 and self.reference_real_direct_cost_per_original_unit>0
                and 0<=self.total_new_hours_per_original_unit*5<=self.total_reference_hours_per_original_unit
                and 0<=self.new_real_direct_cost_per_original_unit*5<=self.reference_real_direct_cost_per_original_unit)


def joint_outcome(surf, trails, *, matched_narrower_operating_scope_verified=False):
    exact=surf["qualifying_net"] and trails["qualifying_net"]
    return dict(both_expand=exact,
                meaningful_prices=exact and surf["affordable_original_growth"] and trails["affordable_original_growth"],
                substantial_labor=exact and surf["labor_original_growth"] and trails["labor_original_growth"],
                ordered_selective=bool(not exact and matched_narrower_operating_scope_verified))
