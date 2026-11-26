"""Audit device scope, stage evidence and original paid-treatment reach."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite

SERVICE_END=date(2036,12,31)
REVIEW_END=date(2038,9,30)
SCORED_YEARS=(2035,2036)


@dataclass(frozen=True)
class WorkingBody:
    largest_installed_transit_dimension_mm: float
    deployed_payload_measured: bool
    actually_traveled_and_localized_under_active_control: bool
    outside_push_only_or_passive: bool
    direct_verified_tissue_action: bool
    untethered_after_controlled_release: bool

    def bounded(self):
        return (isfinite(self.largest_installed_transit_dimension_mm)
                and 0<self.largest_installed_transit_dimension_mm<=10 and self.deployed_payload_measured
                and self.actually_traveled_and_localized_under_active_control and not self.outside_push_only_or_passive)


@dataclass(frozen=True)
class Preclinical:
    authorized_relevant_intact_or_validated_representative_system: bool
    prospectively_matched_and_independently_adjudicated: bool
    target_and_repeated_controlled_intervention_verified: bool
    independently_verified_function_or_biomechanics_and_device_fate: bool
    evidence_ready: date

    def qualifies(self):
        return (self.evidence_ready<=SERVICE_END and self.authorized_relevant_intact_or_validated_representative_system
                and self.prospectively_matched_and_independently_adjudicated
                and self.target_and_repeated_controlled_intervention_verified
                and self.independently_verified_function_or_biomechanics_and_device_fate)


@dataclass(frozen=True)
class FeasibilityEpisode:
    participant: str
    unaffiliated_us_institution: str
    allocation_date: date
    authorized_and_prespecified_previously: bool
    adjudicated_localization_and_intervention: bool
    safety_and_aborted_or_rescue_evidence_complete: bool
    assessed_through: date


def feasibility(episodes,*,original_assignments_audited,ready):
    if not (
        ready<=SERVICE_END and original_assignments_audited and len(episodes)>=20
        and len({x.participant for x in episodes})==len(episodes)
        and len({x.unaffiliated_us_institution for x in episodes if x.unaffiliated_us_institution})>=2
    ):
        return False
    return (any(x.adjudicated_localization_and_intervention for x in episodes)
            and all(x.participant and x.unaffiliated_us_institution and x.authorized_and_prespecified_previously
                    and x.safety_and_aborted_or_rescue_evidence_complete
                    and x.allocation_date+timedelta(days=90)<=x.assessed_through<=ready for x in episodes))


@dataclass(frozen=True)
class Comparative:
    platform_family: str
    indication: str
    independent_dataset: str
    distinct_patient_and_operating_population: str
    declared_scope_before_results: date
    first_comparative_results_read: date
    evidence_ready: date
    independently_adjudicated_matched_lesion_baseline_and_modern_care: bool
    appropriately_randomized: bool
    independent_followup_through_90_days_and_12_months: bool
    objectively_verified_repair_persists: bool
    prespecified_conservative_bound_passed_safety_and_benefit_risk: bool
    clinically_important_function_difference_verified: bool
    clinically_accountable_equivalence_plus_trauma_recovery_or_access_advantage: bool

    def qualifies(self):
        return (bool(self.platform_family and self.indication and self.independent_dataset
                     and self.distinct_patient_and_operating_population)
                and self.declared_scope_before_results<self.first_comparative_results_read<=self.evidence_ready<=SERVICE_END
                and self.independently_adjudicated_matched_lesion_baseline_and_modern_care
                and self.independent_followup_through_90_days_and_12_months and self.objectively_verified_repair_persists
                and self.prespecified_conservative_bound_passed_safety_and_benefit_risk
                and (self.clinically_important_function_difference_verified
                     or self.clinically_accountable_equivalence_plus_trauma_recovery_or_access_advantage))


@dataclass(frozen=True)
class Release:
    platform_family: str
    indication: str
    prospectively_declared_organ_system: str
    exact_indication_permitted_on: date | None
    relevant_us_marketing_authorization_independently_verified: bool
    working_body: WorkingBody
    verified_shared_platform_family: bool
    studies: tuple[Comparative,...]
    randomized_trial_feasible: bool

    def evidence_date(self):
        if not (self.platform_family and self.indication and self.prospectively_declared_organ_system
                and self.working_body.bounded()):
            return None
        valid=[s for s in self.studies if s.qualifies()
               and (s.platform_family,s.indication)==(self.platform_family,self.indication)]
        return min((max(a.evidence_ready,b.evidence_ready) for i,a in enumerate(valid) for b in valid[i+1:]
                    if a.independent_dataset!=b.independent_dataset
                    and a.distinct_patient_and_operating_population!=b.distinct_patient_and_operating_population
                    and (not self.randomized_trial_feasible or a.appropriately_randomized or b.appropriately_randomized)),
                   default=None)

    def eligible_date(self):
        study_date=self.evidence_date()
        if (study_date is None or not self.relevant_us_marketing_authorization_independently_verified
                or self.exact_indication_permitted_on is None or self.exact_indication_permitted_on>SERVICE_END):
            return None
        return max(study_date,self.exact_indication_permitted_on)


@dataclass(frozen=True)
class Care:
    anonymized_patient_id: str
    audited_version_family: str
    exact_indication: str
    center_operating_control_group: str
    actual_treatment_date: date
    outcomes_and_payer_evidence_reviewed_on: date
    paid_routine_indicated_us_use_verified: bool
    independently_audited_original_attempt_and_treatment: bool
    actual_direct_and_untethered_treatment_verified: bool=False


def care_counts(release,patient_records,*,audited_registry_and_outcomes_across_both_years_through_2037):
    gate=release.eligible_date()
    by_year=defaultdict(dict)
    strict_by_year=defaultdict(dict)
    dispositions=Counter()
    for event in sorted(patient_records,key=lambda r:r.actual_treatment_date):
        day=event.actual_treatment_date
        if (event.audited_version_family,event.exact_indication)!=(release.platform_family,release.indication):
            continue
        if not (
            event.anonymized_patient_id and event.center_operating_control_group and day.year in SCORED_YEARS
            and day<=event.outcomes_and_payer_evidence_reviewed_on<=REVIEW_END
            and gate is not None and gate<=day<=SERVICE_END
            and event.paid_routine_indicated_us_use_verified and event.independently_audited_original_attempt_and_treatment
        ):
            dispositions["ineligible_or_unverified"]+=1
            continue
        residents=by_year[day.year]
        if event.anonymized_patient_id in residents:
            dispositions["duplicate_indicated_treatment"]+=1
            continue
        residents[event.anonymized_patient_id]=event.center_operating_control_group
        if event.actual_direct_and_untethered_treatment_verified:
            strict_by_year[day.year][event.anonymized_patient_id]=event.center_operating_control_group

    def counts(cases):
        return {y:{"distinct_patients":len(cases[y]),"independent_centers":len(set(cases[y].values())),
                   "patients_per_center":dict(Counter(cases[y].values()))} for y in SCORED_YEARS}

    def qualifies(cases):
        return (audited_registry_and_outcomes_across_both_years_through_2037
                and all(y["distinct_patients"]>=1000 and y["independent_centers"]>=10 for y in cases.values()))

    broad, strict=counts(by_year),counts(strict_by_year)
    return dict(authorized_with_comparative_evidence=gate is not None, gate_date=gate, counts=broad,strict_counts=strict,
                routine=qualifies(broad),routine_direct_untethered=release.working_body.direct_verified_tissue_action
                and release.working_body.untethered_after_controlled_release and qualifies(strict),
                disposition_counters=dict(dispositions))


def shared_platform(releases,care,verified_registries):
    eligible=defaultdict(set)
    for r in releases:
        registry=(r.platform_family,r.indication) in verified_registries
        if r.verified_shared_platform_family and care_counts(r,care,
            audited_registry_and_outcomes_across_both_years_through_2037=registry)["routine_direct_untethered"]:
            eligible[r.platform_family].add(r.prospectively_declared_organ_system)
    return sorted(k for k,organs in eligible.items() if len(organs)>=3)


def ordered_comparator(exact_routine_verified, matched_scope_by_route, *, national_search_complete=False):
    """Resolve a national choice only after prespecified matched scopes were audited."""
    if exact_routine_verified:
        return "mote"
    if not national_search_complete:
        return "unresolved"
    for route in ("actively_guided_tethered", "local_organ_specific", "manual_or_surgical"):
        if matched_scope_by_route.get(route) is True:
            return route
    return "no_qualified_path_observed"
