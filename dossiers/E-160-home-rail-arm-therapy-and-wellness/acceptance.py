"""Assess original room-rail sessions under independently approved scope."""

from dataclasses import dataclass
from datetime import date

MODES={"massage","stretching"}


@dataclass(frozen=True)
class Session:
    key: str
    day: date
    mode: str
    actual_accepted_endpoint_by_original_deadline: bool
    in_scope_and_active_consented: bool
    overhead_rail_moved_and_credited_contact_performed: bool
    no_routine_manual_loading_or_manipulation: bool
    unresolved_severe_harm_or_operating_fault: bool

    def passes(self, architecture=True, automated=True):
        return (self.actual_accepted_endpoint_by_original_deadline and self.in_scope_and_active_consented
                and not self.unresolved_severe_harm_or_operating_fault
                and (not architecture or self.overhead_rail_moved_and_credited_contact_performed)
                and (not automated or self.no_routine_manual_loading_or_manipulation))


@dataclass(frozen=True)
class Home:
    key: str
    original_paid_independent_occupied_us_scope: bool
    original_sessions: frozenset[str]
    sessions: tuple[Session,...]
    qualified_actual_seated_or_reclined_setup_and_safety: bool
    separately_authorized_indication: str | None=None
    documented_clinician_continues_responsibility: bool=False
    authorized_no_live_supervision_scope_and_recovery: bool=False
    observed_clinical_sessions_without_live_professional: bool=False

    def __post_init__(self):
        if len(self.sessions)!=len(self.original_sessions) or {s.key for s in self.sessions}!=self.original_sessions:
            raise ValueError("Retain all original first sessions, including hold, refusal and rescue.")
        if any(s.mode not in MODES for s in self.sessions):
            raise ValueError("Keep separately defined massage and supported-stretching scopes.")

    def modes(self,start,architecture=True,automated=True,dual=False):
        scoped=self.sessions
        if (not self.original_paid_independent_occupied_us_scope or not self.qualified_actual_seated_or_reclined_setup_and_safety
                or len(scoped)<40 or any(s.unresolved_severe_harm_or_operating_fault for s in scoped)):
            return set()
        passed=[s for s in scoped if s.passes(architecture,automated)]
        if 20*len(passed)<17*len(scoped) or {(s.day-start).days//30 for s in passed}!={0,1,2}:
            return set()
        supported=set()
        for mode in MODES:
            scheduled_mode=[s for s in scoped if s.mode==mode]
            passed_mode=[s for s in passed if s.mode==mode]
            if (scheduled_mode and 20*len(passed_mode)>=17*len(scheduled_mode)
                    and {(s.day-start).days//30 for s in passed_mode}=={0,1,2}):
                supported.add(mode)
        if dual and any(sum(s.mode==m for s in scoped)<10 or 20*sum(s.mode==m for s in passed)<17*sum(s.mode==m for s in scoped)
                    for m in MODES):
            return set()
        return supported


@dataclass(frozen=True)
class Field:
    original_home_ids: frozenset[str]
    homes: tuple[Home,...]
    start: date
    independent_scope_and_configuration_verified: bool

    def __post_init__(self):
        if len(self.homes)!=len(self.original_home_ids) or {h.key for h in self.homes}!=self.original_home_ids:
            raise ValueError("Retain original separately occupied sites.")
        if (self.start.year!=2036 or (date(2036,12,31)-self.start).days<89
                or any(not 0<=(s.day-self.start).days<90 for h in self.homes for s in h.sessions)):
            raise ValueError("Use the original 90-day 2036 cohort.")

    def accepted(self, *, architecture=True, automated=True, dual=False, eligibility=None):
        homes=[h for h in self.homes if eligibility is None or eligibility(h)]
        by=[h.modes(self.start,architecture,automated,dual) for h in homes]
        return self.independent_scope_and_configuration_verified and any(sum(m in s for s in by)>=2 for m in MODES)


@dataclass(frozen=True)
class Clinical:
    indication: str
    matched_site_device_settings_and_population: bool
    prospective_independent_participant_functional_outcome_passed: bool
    recorded_dose_margin_harms_and_followup: bool

    def passed(self):
        return (bool(self.indication) and self.matched_site_device_settings_and_population
                and self.prospective_independent_participant_functional_outcome_passed and self.recorded_dose_margin_harms_and_followup)


@dataclass(frozen=True)
class Cue:
    home: str
    product_or_provider: str
    true_opportunities: int
    independently_timely_cues: int
    negative_windows: int
    independently_cue_free_negative_windows: int
    frozen_90_day_paid_independent_home_scope: bool

    def passed(self):
        return (self.frozen_90_day_paid_independent_home_scope and self.true_opportunities>=40 and self.negative_windows>=40
                and 17*self.true_opportunities<=20*self.independently_timely_cues<=20*self.true_opportunities
                and 9*self.negative_windows<=10*self.independently_cue_free_negative_windows<=10*self.negative_windows)


def score(wellness, *, clinical_fields=(), no_live_fields=(), supported_clinical=(), cue=(),
          independently_matched_validated_wellness_relief_and_followup=False, fixed=None, staffed=None):
    core=wellness.accepted()
    verified={x.indication for x in supported_clinical if x.passed()}
    def qualified(h,indication):
        return h.separately_authorized_indication==indication and h.documented_clinician_continues_responsibility
    clinical_indications={i for i in verified if any(
        f.accepted(eligibility=lambda h:qualified(h,i)) for f in clinical_fields)}
    clinical=core and bool(clinical_indications)
    autonomous=clinical and any(f.accepted(eligibility=lambda h:qualified(h,i)
        and h.authorized_no_live_supervision_scope_and_recovery and h.observed_clinical_sessions_without_live_professional)
        for f in no_live_fields for i in clinical_indications)
    passed=[p for p in cue if p.passed()]
    fixed_ok=not core and fixed is not None and fixed.accepted(architecture=False)
    return dict(rail_wellness=core,dual=core and wellness.accepted(dual=True),clinical=clinical,no_live_supervision=autonomous,
                wellness_relief=core and independently_matched_validated_wellness_relief_and_followup,
                posture_cue=len({p.home for p in passed})>=2 and len({p.product_or_provider for p in passed})>=2,
                ordered_fixed=fixed_ok,ordered_staffed=not core and not fixed_ok and staffed is not None
                  and staffed.accepted(architecture=False,automated=False))
