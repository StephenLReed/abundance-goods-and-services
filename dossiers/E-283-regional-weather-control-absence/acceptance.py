"""Resolve the documented service claim using independently reviewed records."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

CUTOFF=date(2036,12,31)
RESOLUTION=date(2038,9,30)
SEARCH_YEARS=range(2027,2037)


@dataclass(frozen=True)
class RainOpportunity:
    identity: str
    day: date
    independent_registered_24h_and_causal_record: bool
    original_region_km2: Fraction
    counterfactual_mm: Fraction | None
    observed_mm: Fraction | None
    target_mm: Fraction | None
    target_basis: str
    prescreened_ineligible_for_routine_seeding: bool

    def qualifies(self):
        if (self.day>CUTOFF or not self.independent_registered_24h_and_causal_record
                or self.original_region_km2<10000 or self.target_basis not in {"total","increment"}
                or any(v is None for v in (self.counterfactual_mm,self.observed_mm,self.target_mm))
                or self.counterfactual_mm<=0 or self.target_mm<=0):
            return False
        increase=self.observed_mm-self.counterfactual_mm
        outcome=self.observed_mm if self.target_basis=="total" else increase
        return 5*increase>=self.counterfactual_mm and 5*abs(outcome-self.target_mm)<=self.target_mm


@dataclass(frozen=True)
class StormOpportunity:
    identity: str
    meteorological_storm_identity: str
    day: date
    independent_registered_24h_and_causal_record: bool
    attributable_track_change_km: Fraction | None
    attributable_sustained_intensity_change: Fraction | None

    def qualifies(self):
        track=self.attributable_track_change_km
        intensity=self.attributable_sustained_intensity_change
        return (self.day<=CUTOFF and self.independent_registered_24h_and_causal_record
                and ((track is not None and abs(track)>=100) or (intensity is not None and abs(intensity)>=Fraction(15,100))))


@dataclass(frozen=True)
class Programme:
    identity: str
    actual_start: date
    verified_operation_through: date
    reviewer_confirms_same_regular_us_service_and_public_prospective_evidence: bool
    evidence_available_by_resolution: date
    exact_original_rain: frozenset[str]
    exact_original_storm: frozenset[str]
    rain: tuple[RainOpportunity,...]
    storms: tuple[StormOpportunity,...]
    independent_candidate_disposition: str

    def present(self):
        for records,original in ((self.rain,self.exact_original_rain),(self.storms,self.exact_original_storm)):
            if {r.identity for r in records}!=original or len(records)!=len(original):
                raise ValueError("Retain all original opportunities, including cancellation and missing evidence.")
            if any(not self.actual_start<=r.day<=min(CUTOFF,self.verified_operation_through) for r in records):
                raise ValueError("Original scored opportunities must be in the verified programme period through 2036.")
        try:
            year=self.actual_start.year+3
            month=self.actual_start.month
            anniversary=date(year,month,min(self.actual_start.day,monthrange(year,month)[1]))
        except ValueError:
            return False
        if (not self.reviewer_confirms_same_regular_us_service_and_public_prospective_evidence
                or self.evidence_available_by_resolution>RESOLUTION
                or not anniversary<=min(CUTOFF,self.verified_operation_through)
                or not self.verified_operation_through>=date(2027,1,1)):
            return False
        rain=[r for r in self.rain if r.qualifies()]
        storm_ids={r.meteorological_storm_identity for r in self.storms if r.qualifies() and r.meteorological_storm_identity}
        return (len(self.rain)>=10 and 4*len(rain)>=3*len(self.rain)
                and sum(r.prescreened_ineligible_for_routine_seeding for r in rain)>=3) or len(storm_ids)>=3


def score(*, lanes, adequate_lane_years, credible_candidate_registry, reviewed_programmes,
          independent_scope_and_counterfactual_audit):
    reviewed=list(reviewed_programmes)
    if ({r.identity for r in reviewed}!=credible_candidate_registry or len(reviewed)!=len(credible_candidate_registry)
            or any(r.independent_candidate_disposition not in {"resolved","material_gap"} for r in reviewed)):
        raise ValueError("Include one disposition for every independently registered credible lead.")
    expected={(lane,year) for lane in lanes for year in SEARCH_YEARS}
    if not adequate_lane_years<=expected:
        raise ValueError("Adequate lanes must refer to the frozen national search.")
    qualified=[r.identity for r in reviewed if r.present()]
    adequate=(len(lanes)>=58 and expected==adequate_lane_years and independent_scope_and_counterfactual_audit
              and all(r.independent_candidate_disposition=="resolved" and r.evidence_available_by_resolution<=RESOLUTION for r in reviewed))
    return dict(outcome="present" if qualified else "absent" if adequate else "unresolved",
                qualifying_programmes=qualified,coverage_resolved=adequate,verified_lane_years=len(adequate_lane_years),
                frozen_lane_years=len(expected))
