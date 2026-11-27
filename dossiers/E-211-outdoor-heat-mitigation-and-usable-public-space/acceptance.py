"""Audit original heat exposure, retained outdoor use, and independent regional claims."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction

MARKETS = {"el_paso", "houston"}
YEARS = {2035,2036}


@dataclass(frozen=True)
class SiteDay:
    site: str
    market: str
    day: date
    longest_matched_condition_minutes: int
    measured_temperature_floor_c: Fraction
    relevant_rh_limit_across_qualified_minutes: Fraction
    scheduled_eligible_hours: Fraction
    actual_outdoor_visitor_minutes: Fraction
    independently_verified_background_and_original_seat_frame: bool
    closed: bool

    def qualifies(self, severe=False):
        if (not 0<=self.relevant_rh_limit_across_qualified_minutes<=1
                or self.scheduled_eligible_hours<=0 or self.actual_outdoor_visitor_minutes<0
                or (self.closed and self.actual_outdoor_visitor_minutes!=0)):
            raise ValueError("Retain original scheduled hours and zero outdoor minutes during closure.")
        if self.market=="el_paso":
            hot = self.measured_temperature_floor_c>=(45 if severe else 40) and self.relevant_rh_limit_across_qualified_minutes<=Fraction(35,100)
        else:
            hot = self.measured_temperature_floor_c>=(38 if severe else 35) and self.relevant_rh_limit_across_qualified_minutes>=Fraction(60 if severe else 55,100)
        return self.independently_verified_background_and_original_seat_frame and hot and self.longest_matched_condition_minutes>=60


@dataclass(frozen=True)
class SiteContrast:
    original_weather_qualified_site_dates: frozenset[tuple[str,date]]
    equally_weighted_matched_independent_measurements_and_safety: bool
    shaded_usable_area_fraction: Fraction
    shade_vs_exposed_utci_decrease_c: Fraction
    shade_vs_exposed_mrt_decrease_c: Fraction
    incremental_mist_utci_decrease_c: Fraction
    incremental_mist_dry_bulb_decrease_c: Fraction
    water_and_drainage_instrumentation_verified: bool
    incremental_surface_decrease_c: Fraction
    incremental_pedestrian_mrt_decrease_c: Fraction
    pavement_p90_utci_upper_increase_c: Fraction
    integrated_utci_decrease_c: Fraction
    integrated_utci_decrease_lower_c: Fraction
    original_baseline_mean_visitor_minutes_per_hour: Fraction
    visitor_minutes_per_hour_relative_gain: Fraction
    visitor_minutes_relative_gain_lower: Fraction
    waiting_and_access_p90_utci_upper_increase_c: Fraction
    recurring_contract_ordinary_access_seating_and_refuge_verified: bool

    def shade(self):
        return (Fraction(4,5)<=self.shaded_usable_area_fraction<=1 and self.shade_vs_exposed_utci_decrease_c>=3
                and self.shade_vs_exposed_mrt_decrease_c>0)

    def mist(self):
        return (self.shade() and self.incremental_mist_utci_decrease_c>=1 and self.incremental_mist_dry_bulb_decrease_c>=1
                and self.water_and_drainage_instrumentation_verified)

    def components(self):
        return (self.mist() and self.incremental_surface_decrease_c>=4 and self.incremental_pedestrian_mrt_decrease_c>=1
                and self.pavement_p90_utci_upper_increase_c<=Fraction(1,2))

    def outdoor_service(self):
        if (self.integrated_utci_decrease_lower_c>self.integrated_utci_decrease_c
                or self.visitor_minutes_relative_gain_lower>self.visitor_minutes_per_hour_relative_gain):
            raise ValueError("An independent conservative lower bound cannot exceed the observed point result.")
        return (self.integrated_utci_decrease_lower_c>=4
                and self.original_baseline_mean_visitor_minutes_per_hour>=10 and self.visitor_minutes_relative_gain_lower>=Fraction(1,5)
                and self.waiting_and_access_p90_utci_upper_increase_c<=Fraction(1,2)
                and self.recurring_contract_ordinary_access_seating_and_refuge_verified)

    def usable(self):
        return self.components() and self.outdoor_service()


def controls(days, roster, reviewed, severe):
    hot=[r for r in days if r.qualifies(severe)]
    counts={(m,y):{(r.site,r.day) for r in hot if r.market==m and r.day.year==y} for m in MARKETS for y in YEARS}
    if set(reviewed)!=counts.keys():
        return []
    for (market,year),dates in counts.items():
        ref=reviewed[market,year]
        if (len(roster[market])<3 or any(sum(s==k for s,_ in dates)<10 for k in roster[market])
                or ref.original_weather_qualified_site_dates!=dates
                or not ref.equally_weighted_matched_independent_measurements_and_safety):
            return []
    return list(reviewed.values())


def evaluate(days, *, exact_original_calendar, independently_frozen_unaffiliated_site_roster, independent_matched_normal,
             independent_matched_severe=None, original_market_candidate_lower95_reach=None,
             independent_fixed_shade_with_refuge=None):
    records=list(days)
    roster=independently_frozen_unaffiliated_site_roster
    keys={(r.market,r.site,r.day) for r in records}
    if (set(roster)!=MARKETS or len(keys)!=len(records) or keys!=exact_original_calendar
            or any(r.market not in MARKETS or r.site not in roster[r.market] or r.day.year not in YEARS for r in records)
            or len(set().union(*roster.values()))!=sum(len(v) for v in roster.values())):
        raise ValueError("Retain every original site-day, disjoint market roster and both approved periods.")
    normal=controls(records,roster,independent_matched_normal,False)
    severe=controls(records,roster,independent_matched_severe or {},True)
    fixed=controls(records,roster,independent_fixed_shade_with_refuge or {},False)
    integrated=bool(normal and all(r.usable() for r in normal))
    reach=original_market_candidate_lower95_reach
    return dict(shade=bool(normal and all(r.shade() for r in normal)),mist=bool(normal and all(r.mist() for r in normal)),
                three_components=bool(normal and all(r.components() for r in normal)),integrated=integrated,
                wider=bool(integrated and reach and set(reach)=={(m,y) for m in MARKETS for y in YEARS}
                    and all(Fraction(1,4)<=v<=1 for v in reach.values())),
                additional_severe=bool(integrated and severe and all(r.usable() for r in severe)),
                ordered_fixed_shade=bool(not integrated and fixed and all(r.outdoor_service() for r in fixed)),
                normal_original_weather_evidence=bool(normal),severe_original_weather_evidence=bool(severe))


@dataclass(frozen=True)
class RegionalClaimAudit:
    documented_years_of_actual_operation: int
    research_prospective_registered_and_causally_verified: bool
    originally_assessed_rain_events: int
    qualifying_rain_events: int
    qualifying_rain_events_in_prescreened_nonroutine_conditions: int
    assessed_region_km2: Fraction
    distinct_qualifying_storms: int

    def establishes_service(self):
        if not 0<=self.qualifying_rain_events_in_prescreened_nonroutine_conditions<=self.qualifying_rain_events<=self.originally_assessed_rain_events:
            raise ValueError("Keep originally assessed attempts and independently classified results.")
        rain=(self.assessed_region_km2>=10000 and self.originally_assessed_rain_events>=10
              and 4*self.qualifying_rain_events>=3*self.originally_assessed_rain_events
              and self.qualifying_rain_events_in_prescreened_nonroutine_conditions>=3)
        return (self.documented_years_of_actual_operation>=3 and self.research_prospective_registered_and_causally_verified
                and (rain or self.distinct_qualifying_storms>=3))


def absence_of_regional_control(claims, independently_adequate_registry_coverage):
    if any(c.establishes_service() for c in claims):
        return False
    return True if independently_adequate_registry_coverage else None
