"""Accept independent commercial use, clinical adjudication and comparative evidence."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

QUARTERS=(2,4)


@dataclass(frozen=True)
class Session:
    key: str
    wearer: str
    activity: str
    independent_supported_audio_visual_tracking_and_real_outcome: bool
    uninterrupted_voluntary_minutes: float
    sustained_refresh_hz: float

    def passed(self):
        return (self.independent_supported_audio_visual_tracking_and_real_outcome
                and self.uninterrupted_voluntary_minutes>=20 and self.sustained_refresh_hz>=60)


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    independent_ordinary_paid_scope_and_validated_audiovisual_activity_use: bool
    original_session_ids: frozenset[str]
    original_sessions: tuple[Session,...]
    separately_approved_non_recreational_multiplayer_purposes: frozenset[str]
    independent_measured_motion_to_photon_p95_ms: float
    matched_randomized_same_activity_and_clustered_interval: bool
    presence_scale_gain: float
    presence_gain_lower95: float

    def __post_init__(self):
        if (len(self.original_sessions)!=len(self.original_session_ids)
                or {s.key for s in self.original_sessions}!=self.original_session_ids):
            raise ValueError("Keep original sessions including stops and missing outcomes.")

    def passed(self):
        sessions=self.original_sessions
        activities={s.activity for s in sessions}
        if (self.quarter not in QUARTERS or not self.independent_ordinary_paid_scope_and_validated_audiovisual_activity_use
                or len(sessions)<200 or len({s.wearer for s in sessions})<50 or len(activities)<2
                or not activities & self.separately_approved_non_recreational_multiplayer_purposes
                or not 0<=self.independent_measured_motion_to_photon_p95_ms<=50
                or not self.matched_randomized_same_activity_and_clustered_interval
                or not .5<=self.presence_scale_gain<=6 or not 0<self.presence_gain_lower95<=self.presence_scale_gain):
            return False
        for activity in activities:
            rows=[s for s in sessions if s.activity==activity]
            if len(rows)<80 or 10*sum(s.passed() for s in rows)<9*len(rows):
                return False
        return True


@dataclass(frozen=True)
class Adult:
    key: str
    provider: str
    quarter: int
    verified_paid_ordinary_adult_and_actual_accepted_voluntary_use: bool
    original_weeks_with_actual_use: frozenset[int]
    six_month_distinct_repeat_use_verified: bool=False

    def passed(self):
        return self.verified_paid_ordinary_adult_and_actual_accepted_voluntary_use and len(self.original_weeks_with_actual_use)>=6


@dataclass(frozen=True)
class Cohort:
    cohort: str
    baseline: date
    ended: date
    independently_linked_qualified_use_and_baseline_behavior_health: bool
    real_study_elapsed_at_least_12_months_and_attrition_accounted: bool
    independent_qualifying_adjudicated_cases: frozenset[str]
    corroborated_loss_of_control_continuation_despite_harm_and_three_month_impact: bool

    def passed(self):
        return (self.baseline<=date(2036,12,31) and self.baseline<self.ended<=date(2037,12,31)
                and self.independently_linked_qualified_use_and_baseline_behavior_health
                and self.real_study_elapsed_at_least_12_months_and_attrition_accounted
                and self.corroborated_loss_of_control_continuation_despite_harm_and_three_month_impact
                and len(self.independent_qualifying_adjudicated_cases)>=30)


@dataclass(frozen=True)
class Excess:
    independent_sample: str
    registered_baseline_negative_matched_prospective_and_sensitivity_verified: bool
    adjusted_absolute_incidence_excess: float
    independent_lower95: float

    def passed(self):
        return (self.registered_baseline_negative_matched_prospective_and_sensitivity_verified
                and .005<=self.adjusted_absolute_incidence_excess<=1
                and 0<self.independent_lower95<=self.adjusted_absolute_incidence_excess)


@dataclass(frozen=True)
class Care:
    independent_paid_programs_with_qualified_service_by_2036: int
    enrollment_completed: date
    six_month_outcomes_completed: date
    allocated_original: int
    independently_verified_active_control_appropriate_power_and_meaningful_function: bool
    independently_adjusted_gain: float
    independently_adjusted_gain_lower95: float

    def passed(self):
        return (self.independent_paid_programs_with_qualified_service_by_2036>=2
                and self.enrollment_completed<=date(2037,6,30)
                and self.enrollment_completed<self.six_month_outcomes_completed<=date(2037,12,31)
                and self.allocated_original>=100
                and self.independently_verified_active_control_appropriate_power_and_meaningful_function
                and .1<=self.independently_adjusted_gain<=1 and 0<self.independently_adjusted_gain_lower95<=self.independently_adjusted_gain)


def scope(users):
    groups=defaultdict(set)
    for u in users:
        groups[u.provider].add(u.key)
    kept=[keys for keys in groups.values() if len(keys)>=100]
    return len(kept)>=2 and len(set().union(*kept))>=1000


def score(users,audits,*,cohorts=(),evidence_cohorts_independent=False,excess=(),care=None,
          independently_verified_gaming_clinical_subset=False,independent_us_adult_population=None,
          verified_representative_active_counts=None,matched_flat_or_lite=False,matched_offline=False):
    if len({(a.provider,a.quarter) for a in audits})!=len(audits) or len({(u.key,u.provider,u.quarter) for u in users})!=len(users):
        raise ValueError("Use one independent enrollment per user-provider and quarter and one audit per provider.")
    ready={(a.provider,a.quarter) for a in audits if a.passed()}
    active=[u for u in users if u.passed() and (u.provider,u.quarter) in ready]
    core=all(scope(u for u in active if u.quarter==q) for q in QUARTERS)
    assessed={c.cohort:c.independent_qualifying_adjudicated_cases for c in cohorts if c.passed()}
    harm=core and evidence_cohorts_independent and len(assessed)>=2 and len(set().union(*assessed.values()))>=100
    reach=bool(core and independent_us_adult_population and independent_us_adult_population>0 and verified_representative_active_counts
               and all(independent_us_adult_population<=100*verified_representative_active_counts.get(q,0)
                       and verified_representative_active_counts[q]<=independent_us_adult_population for q in QUARTERS))
    flat=not core and matched_flat_or_lite
    return dict(core=core,documented_impairment=harm,excess=harm and len({x.independent_sample for x in excess if x.passed()})>=2,
                gaming_diagnosis=harm and independently_verified_gaming_clinical_subset,care=harm and care is not None and care.passed(),
                reach=reach,six_month=core and all(scope(u for u in active if u.quarter==q and u.six_month_distinct_repeat_use_verified)
                    for q in QUARTERS),ordered_flat=flat,ordered_offline=not core and not flat and matched_offline)
