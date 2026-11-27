"""Score paid routine cleaning and matched clinical evidence using frozen observed records."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Evidence:
    offering: str
    independent_matching_version_population_and_blinded_protocol: bool
    all_assigned_followup_and_missingness_audited: bool
    comparator_immediate_whole_mouth_improvement_pp: float
    immediate_lower95_whole_pp: float
    immediate_lower95_gumline_pp: float
    residual_upper95_whole_pp: float
    residual_upper95_gumline_pp: float
    assigned_weeks: int
    absolute_tolerance_and_no_important_excess_harm: bool
    confirmed_or_plausible_unresolved_serious_device_harm: bool
    single_insertion_version_verified: bool=False
    prespecified_actual_soft_surface_benefit_validated: bool=False
    prevention_months_by_2036: int=0
    independent_bleeding_change_upper95_pp: float | None=None
    separate_professional_reference_and_referral_diagnosis_validated: bool=False

    def core(self):
        return (self.independent_matching_version_population_and_blinded_protocol
                and self.all_assigned_followup_and_missingness_audited
                and self.comparator_immediate_whole_mouth_improvement_pp>=20
                and min(self.immediate_lower95_whole_pp,self.immediate_lower95_gumline_pp)>-10
                and self.assigned_weeks>=8 and max(self.residual_upper95_whole_pp,self.residual_upper95_gumline_pp)<10
                and self.absolute_tolerance_and_no_important_excess_harm
                and not self.confirmed_or_plausible_unresolved_serious_device_harm)

    def prevention(self):
        return (self.prevention_months_by_2036>=12 and self.independent_bleeding_change_upper95_pp is not None
                and self.independent_bleeding_change_upper95_pp<5)


@dataclass(frozen=True)
class Session:
    key: str
    day: date
    ongoing_consent_and_initial_fit_in_scope: bool
    independently_timely_accepted_cleaning_both_arches_and_gumline: bool
    original_has_toothwise_guidance_or_manual_finishing: bool
    actual_one_insertion: bool=False
    additional_actual_benefit_all_validated_soft_surfaces: bool=False

    def passed(self):
        return (self.ongoing_consent_and_initial_fit_in_scope and self.independently_timely_accepted_cleaning_both_arches_and_gumline
                and not self.original_has_toothwise_guidance_or_manual_finishing)


@dataclass(frozen=True)
class Home:
    key: str
    offering: str
    original_first_twenty: frozenset[str]
    sessions: tuple[Session,...]
    paid_independent_occupied_us_and_one_original_resident_fit_version: bool
    verified_maintenance_tolerance_and_independent_safety: bool
    unresolved_plausible_serious_harm: bool
    actual_validated_diagnostic_episode_with_review_and_needed_referral: bool=False

    def __post_init__(self):
        if len(self.sessions)!=len(self.original_first_twenty) or {s.key for s in self.sessions}!=self.original_first_twenty:
            raise ValueError("Keep every original first scheduled opportunity, including refused or incomplete sessions.")

    def passed(self,start,mode):
        if (not self.paid_independent_occupied_us_and_one_original_resident_fit_version
                or not self.verified_maintenance_tolerance_and_independent_safety or self.unresolved_plausible_serious_harm
                or len(self.sessions)!=20):
            return False
        passed=[s for s in self.sessions if s.passed()]
        if mode in ("one_insertion","soft"):
            passed=[s for s in passed if s.actual_one_insertion]
        if mode=="soft":
            passed=[s for s in passed if s.additional_actual_benefit_all_validated_soft_surfaces]
        return len(passed)>=18 and {(s.day-start).days//30 for s in passed}=={0,1,2}


def score(start,homes,evidence, *, independently_matched_toothwise_routine=False, independently_matched_caregiver_routine=False):
    if start.year!=2036 or (date(2036,12,31)-start).days<89 or any(
            not 0<=(s.day-start).days<90 for h in homes for s in h.sessions):
        raise ValueError("Use a common original 90-day window wholly within 2036.")
    if len({e.offering for e in evidence})!=len(evidence) or len({(h.key,h.offering) for h in homes})!=len(homes):
        raise ValueError("Supply one original household-offering and evidence record for the study cohort.")
    suspended={h.offering for h in homes if h.unresolved_plausible_serious_harm}
    verified={e.offering:e for e in evidence if e.offering not in suspended and e.core()}

    def matched(mode,eligibility):
        accepted=[h for h in homes if h.offering in verified and eligibility(h,verified[h.offering]) and h.passed(start,mode)]
        return len({h.key for h in accepted})>=5 and len({h.offering for h in accepted})>=2

    core=matched("core",lambda h,e:True)
    auto=core and matched("one_insertion",lambda h,e:e.single_insertion_version_verified)
    extra=auto and matched("soft",lambda h,e:e.single_insertion_version_verified and e.prespecified_actual_soft_surface_benefit_validated)
    lowered=not core and independently_matched_toothwise_routine
    return dict(core=core,one_insertion=auto,soft=extra,prevention=core and matched("core",lambda h,e:e.prevention()),
                diagnosed=core and matched("core",lambda h,e:e.separate_professional_reference_and_referral_diagnosis_validated
                    and h.actual_validated_diagnostic_episode_with_review_and_needed_referral),
                ordered_toothwise=lowered,ordered_caregiver=not core and not lowered and independently_matched_caregiver_routine)
