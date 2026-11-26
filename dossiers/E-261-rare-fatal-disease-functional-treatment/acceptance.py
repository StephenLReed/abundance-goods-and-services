"""Audit a frozen clinically relevant rare-disease functional effect and access."""

from dataclasses import dataclass
from datetime import date
from math import ceil,isfinite

BASELINE=date(2026,11,24)
END=date(2036,9,30)
REVIEW=date(2038,9,30)


@dataclass(frozen=True)
class Condition:
    identifier: str
    documented_by: date
    clinical_subtype_fixed_on: date
    estimated_us_affected: int
    historically_defined_nonmalignant_severe_group: bool
    baseline_mortality_risk_fraction: float
    baseline_risk_observation_days: int
    acute: bool
    attributable_excess_and_adequate_comparable_baseline_verified: bool
    no_already_established_same_scope_restoration_at_cutoff: bool
    confirmed_ultrarare_eligible_subgroup_size: int | None=None

    def eligible(self):
        return (bool(self.identifier) and self.documented_by<=BASELINE and self.clinical_subtype_fixed_on<=END
                and 0<self.estimated_us_affected<200000 and self.historically_defined_nonmalignant_severe_group
                and .20<=self.baseline_mortality_risk_fraction<=1
                and 0<self.baseline_risk_observation_days<=(90 if self.acute else 1827)
                and self.attributable_excess_and_adequate_comparable_baseline_verified
                and self.no_already_established_same_scope_restoration_at_cutoff)

    def required_access(self):
        small=self.confirmed_ultrarare_eligible_subgroup_size
        if small is None:
            return 100
        if not 0<small<=self.estimated_us_affected:
            raise ValueError("Use an independently established domestic eligible-population denominator.")
        return max(10,ceil(.1*small)) if small<1000 else 100


@dataclass(frozen=True)
class Evidence:
    original_protocol: str
    independent_source: str
    distinct_patient_population: str
    indication: str
    endpoint_rule_frozen_before_any_results: bool
    prospective_multicenter_controlled_trial: bool
    exceptional_rarity_justifies_independent_adjudicated_causal_comparison: bool
    original_attempts_matched_contemporary_care_and_harms_verified: bool
    required_function_and_persistence_observed: bool
    followup_months_for_progressive: int
    followup_days_for_acute: int
    point_functional_advantage: float
    prespecified_clinically_important_margin: float
    lower95_between_group_above_no_benefit: float
    direct_within_patient_recovery_or_defined_acute_independence: bool
    death_and_prespecified_rescue_handled_as_unfavorable: bool
    first_comparative_results_reviewed_on: date
    observed_through: date
    audit_completed: date

    def qualifies(self,condition):
        return (bool(self.original_protocol and self.independent_source and self.distinct_patient_population)
                and self.indication==condition.identifier and self.endpoint_rule_frozen_before_any_results
                and condition.clinical_subtype_fixed_on<self.first_comparative_results_reviewed_on<=self.audit_completed
                and (self.prospective_multicenter_controlled_trial
                     or self.exceptional_rarity_justifies_independent_adjudicated_causal_comparison)
                and self.original_attempts_matched_contemporary_care_and_harms_verified
                and self.required_function_and_persistence_observed
                and (self.followup_days_for_acute>=90 if condition.acute else self.followup_months_for_progressive>=12)
                and all(isfinite(x) for x in (self.prespecified_clinically_important_margin,self.point_functional_advantage,
                                             self.lower95_between_group_above_no_benefit))
                and 0<self.prespecified_clinically_important_margin<=self.point_functional_advantage
                and 0<self.lower95_between_group_above_no_benefit<=self.point_functional_advantage
                and self.direct_within_patient_recovery_or_defined_acute_independence
                and self.death_and_prespecified_rescue_handled_as_unfavorable
                and BASELINE<self.observed_through<=min(END,self.audit_completed)
                and self.audit_completed<=REVIEW)


@dataclass(frozen=True)
class Treatment:
    patient_id: str
    unaffiliated_care_site: str
    indicated_condition: str
    protocol: str
    completed_on: date
    independent_audit_date: date
    actual_qualifying_nontrial_legal_completion_and_followup: bool
    payment_or_ordinary_funding_verified: bool


def resolve(condition,studies,treatments,*,protocol,legal_since,ordinary_pathway_new_since_baseline,
            unchanged_conditional_authorization=False, original_access_and_attempt_denominator_audited=False):
    candidate=condition.eligible()
    valid=[s for s in studies if candidate and s.original_protocol==protocol and s.qualifies(condition)]
    evidence=any(a.independent_source!=b.independent_source and a.distinct_patient_population!=b.distinct_patient_population
                 and (a.prospective_multicenter_controlled_trial or b.prospective_multicenter_controlled_trial)
                 for i,a in enumerate(valid) for b in valid[i+1:])
    people={}
    for row in sorted(treatments,key=lambda item:item.completed_on):
        if (row.patient_id and row.unaffiliated_care_site and row.indicated_condition==condition.identifier
                and row.protocol==protocol and legal_since is not None and legal_since<=row.completed_on<=END
                and row.completed_on<=row.independent_audit_date<=REVIEW
                and row.actual_qualifying_nontrial_legal_completion_and_followup and row.payment_or_ordinary_funding_verified):
            people.setdefault(row.patient_id,row.unaffiliated_care_site)
    sites=len(set(people.values()))
    ordinary=(evidence and original_access_and_attempt_denominator_audited
              and len(people)>=condition.required_access() and sites>=3)
    return dict(candidate_eligible=candidate, verified_clinical_proof=evidence, routine_scope_verified=ordinary,
                new_outcome_with_routine_access=ordinary and ordinary_pathway_new_since_baseline,
                updated_proof_under_unchanged_conditional_authorization=ordinary and unchanged_conditional_authorization,
                distinct_residents=len(people),independent_sites=sites,required_residents=condition.required_access())


@dataclass(frozen=True)
class ReversalSequence:
    same_parent_regimen: str
    documented_first_indicated_same_regimen_exposure_on: date
    syndrome_attribution_date: date
    benefit_and_access_end: date
    independently_verified_full_E080_systemic_proof_and_delivery_by_end: bool
    specifically_causal_repeated_or_intensive_reversal_syndrome_confirmed: bool
    distinct_treatment_replicated_and_lawful_access_with_one_year_persistence: bool
    therapeutic_followup_months: int

    def qualifies(self):
        return (bool(self.same_parent_regimen)
                and self.documented_first_indicated_same_regimen_exposure_on<date(2032,1,1)
                and self.documented_first_indicated_same_regimen_exposure_on<self.syndrome_attribution_date<=date(2033,9,30)
                and self.syndrome_attribution_date<self.benefit_and_access_end<=END
                and self.independently_verified_full_E080_systemic_proof_and_delivery_by_end
                and self.specifically_causal_repeated_or_intensive_reversal_syndrome_confirmed
                and self.distinct_treatment_replicated_and_lawful_access_with_one_year_persistence
                and self.therapeutic_followup_months>=12)
