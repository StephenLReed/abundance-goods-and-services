"""Verify endogenous phase, distinct clinical results and ordinary paid trip use."""

from dataclasses import dataclass
from datetime import date

CUTOFF = date(2036,12,31)
QUARTERS = ("2036-Q2","2036-Q4")


@dataclass(frozen=True)
class Trial:
    independent_team: str
    participants: frozenset[str]
    direction: str
    version: str
    available_for_audit: date
    effective_per_arm_floor: int
    randomized_registered_originals: bool
    appropriate_masking_and_identical_behavior_support: bool
    powered_joint_outcomes_and_missingness: bool
    meaningful_transdermal_action: bool
    endogenous_marker_separated_from_active_substance: bool
    phase_expected_direction_hours: float
    phase_lower_95_hours: float
    sleep_schedule_independently_observed: bool
    verified_predeparture_use_and_actual_five_to_nine_zone_route: bool
    first_72h_validated_symptom_measure: bool
    symptoms_effect: float
    symptoms_anchored_threshold: float
    symptoms_lower: float
    daytime_function_effect: float
    daytime_anchored_threshold: float
    daytime_lower: float
    adverse_and_tolerability_acceptable: bool

    def phase(self, route):
        return (bool(self.participants) and self.available_for_audit<=CUTOFF
                and self.effective_per_arm_floor>=70 and len(self.participants)>=2*self.effective_per_arm_floor
                and self.randomized_registered_originals and self.appropriate_masking_and_identical_behavior_support
                and self.powered_joint_outcomes_and_missingness
                and (route!="patch" or self.meaningful_transdermal_action)
                and self.endogenous_marker_separated_from_active_substance
                and self.phase_expected_direction_hours>=1 and self.phase_lower_95_hours>0
                and self.sleep_schedule_independently_observed and self.adverse_and_tolerability_acceptable)

    def field(self, route):
        return (self.phase(route) and self.verified_predeparture_use_and_actual_five_to_nine_zone_route
                and self.first_72h_validated_symptom_measure and 0<self.symptoms_anchored_threshold<=self.symptoms_effect
                and self.symptoms_lower>0 and 0<self.daytime_anchored_threshold<=self.daytime_function_effect
                and self.daytime_lower>0)


def replicated(trials, direction, version, route, field=True):
    chosen=tuple(t for t in trials if t.direction==direction and t.version==version
                 and (t.field(route) if field else t.phase(route)))
    return any(a.independent_team!=b.independent_team and a.participants.isdisjoint(b.participants)
               for i,a in enumerate(chosen) for b in chosen[i+1:])


@dataclass(frozen=True)
class OriginalTrip:
    adult: str
    trip: str
    paid_and_actually_used: bool
    actual_route_eligible_and_timely: bool
    observed_on: date
    authorized_before_original_use: bool

    def counts(self, quarter):
        q=(self.observed_on.month-1)//3+1
        return (f"{self.observed_on.year}-Q{q}"==quarter and self.paid_and_actually_used
                and self.actual_route_eligible_and_timely and self.authorized_before_original_use)


@dataclass(frozen=True)
class ProviderQuarter:
    provider: str
    quarter: str
    direction: str
    version: str
    network_independent_documentation: bool
    original_accepted_commitments_complete: bool
    audited: tuple[OriginalTrip, ...]
    counted_register: tuple[OriginalTrip, ...]

    def qualifies(self):
        originals={e.trip:e for e in self.audited}
        register={e.trip:e for e in self.counted_register}
        return (self.network_independent_documentation and self.original_accepted_commitments_complete
                and len(originals)==len(self.audited)>=200 and len(register)==len(self.counted_register)
                and all(e.trip in register and register[e.trip]==e for e in self.audited if e.counts(self.quarter))
                and sum(e.counts(self.quarter) for e in self.audited)>=.90*len(originals)
                and len({e.adult for e in self.counted_register if e.counts(self.quarter)})>=100)


def paid(rows, direction, version):
    for quarter in QUARTERS:
        selected=tuple(r for r in rows if (r.direction,r.version,r.quarter)==(direction,version,quarter))
        route={r.provider for r in selected}
        if len(route)<2 or len(route)!=len(selected) or not all(r.qualifies() for r in selected):
            return False
        people={e.adult for r in selected for e in r.counted_register if e.counts(quarter)}
        if len(people)<1000:
            return False
    return True
