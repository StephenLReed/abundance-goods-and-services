"""Score reciprocal contacts and cautiously adjudicate the independent study."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction

LANES={"clinic","salon","bank","repair"}


@dataclass(frozen=True)
class Contact:
    day: date
    person: str
    other: str
    outside_same_household: bool
    actual_reciprocal_live_human_contact_verified: bool
    current_event_confirmation_permission: bool


def original_pair_days(events):
    return {(e.day,frozenset({e.person,e.other})) for e in events
            if e.person and e.other and e.person!=e.other and e.outside_same_household
            and e.actual_reciprocal_live_human_contact_verified and e.current_event_confirmation_permission}


@dataclass(frozen=True)
class Catchment:
    identity: str
    original_adult_ids: frozenset[str]
    outside_major_urban_core: bool
    independent_us_catchment_and_assignment_before_opt_in_and_shift: bool
    prospectively_verified_completed_migration_and_contact_loss: bool
    original_lane_visit_ratios: dict[str,Fraction]
    effective_offer_clusters: int
    effective_delayed_clusters: int
    preregistered_power_and_cross_arm_spillover_handling_verified: bool

    def valid(self):
        return (len(self.original_adult_ids)>=2000 and self.independent_us_catchment_and_assignment_before_opt_in_and_shift
                and self.prospectively_verified_completed_migration_and_contact_loss
                and set(self.original_lane_visit_ratios)<=LANES
                and sum(0<=x<=Fraction(3,4) for x in self.original_lane_visit_ratios.values())>=2
                and min(self.effective_offer_clusters,self.effective_delayed_clusters)>=20
                and self.preregistered_power_and_cross_arm_spillover_handling_verified)


@dataclass(frozen=True)
class Effect:
    independently_matched_stable_service_baseline_and_offer_analysis: bool
    retained_every_original_eligible_assigned_adult: bool
    valid_joint_cluster_aware_inference_and_months_6_through_12: bool
    baseline_positive_contact_loss: Fraction
    net_attributable_live_outside_household_gain: Fraction
    attributable_recovery_lower95: Fraction
    loneliness_worsening_upper95_baseline_sd: Fraction
    weak_tie_attributable_gain: Fraction
    baseline_positive_weak_tie_loss: Fraction

    def recover(self):
        if self.baseline_positive_contact_loss<=0:
            return False
        point=self.net_attributable_live_outside_household_gain/self.baseline_positive_contact_loss
        return (self.independently_matched_stable_service_baseline_and_offer_analysis
                and self.retained_every_original_eligible_assigned_adult and self.valid_joint_cluster_aware_inference_and_months_6_through_12
                and Fraction(3,4)<=self.attributable_recovery_lower95<=point)

    def preserves(self):
        return self.recover() and self.loneliness_worsening_upper95_baseline_sd<Fraction(1,5)

    def weak(self):
        return (self.preserves() and self.baseline_positive_weak_tie_loss>0
                and 0<self.weak_tie_attributable_gain
                and 5*self.weak_tie_attributable_gain>=2*self.net_attributable_live_outside_household_gain
                and 2*self.weak_tie_attributable_gain>=self.baseline_positive_weak_tie_loss)


@dataclass(frozen=True)
class NaturalLoss:
    natural_and_willing_loss_with_independently_matched_available_contacts: bool
    reports_declined_never_enrolled_and_voluntary_departure_separately: bool
    independent_adjustment_and_pretrend_attrition_and_multiplicity: bool
    relative_contact_loss_point: Fraction
    relative_contact_loss_lower_after_adjustment: Fraction
    loneliness_worsening_point_sd: Fraction
    loneliness_worsening_lower_after_adjustment_sd: Fraction

    def passes(self):
        contact=(self.relative_contact_loss_point>=Fraction(15,100)
                 and 0<self.relative_contact_loss_lower_after_adjustment<=self.relative_contact_loss_point)
        lonely=(self.loneliness_worsening_point_sd>=Fraction(1,5)
                and 0<self.loneliness_worsening_lower_after_adjustment_sd<=self.loneliness_worsening_point_sd)
        return (self.natural_and_willing_loss_with_independently_matched_available_contacts
                and self.reports_declined_never_enrolled_and_voluntary_departure_separately
                and self.independent_adjustment_and_pretrend_attrition_and_multiplicity and (contact or lonely))


def score(catchments, *, original_catchment_ids, verified_independently_unrelated,
          consent_member_control_and_actual_operational_capacity,
          observed, natural_loss=None, pew_worded_representative_member_upper=None,
          comparable_ordinary_effect=None):
    catchments=list(catchments)
    if (len(catchments)!=len(original_catchment_ids) or {r.identity for r in catchments}!=original_catchment_ids
            or len(set().union(*(r.original_adult_ids for r in catchments)))!=sum(len(r.original_adult_ids) for r in catchments)):
        raise ValueError("Retain each original assigned adult once across all frozen catchments.")
    evidence=(len(catchments)>=2 and verified_independently_unrelated and all(c.valid() for c in catchments)
              and sum(len(c.original_adult_ids) for c in catchments)>=10000
              and any(c.outside_major_urban_core for c in catchments))
    operating=evidence and consent_member_control_and_actual_operational_capacity
    full=operating and observed.preserves()
    gap=full and natural_loss is not None and natural_loss.passes()
    return dict(transition_verified=evidence,operational=operating,contact_recovery=operating and observed.recover(),
                functional=full,weak_tie=operating and observed.weak(),natural_access_loss=gap,
                rare_frequent_loneliness=gap and pew_worded_representative_member_upper is not None
                    and 0<=pew_worded_representative_member_upper<Fraction(5,100),
                ordered_ordinary=not full and evidence and comparable_ordinary_effect is not None and comparable_ordinary_effect.preserves())
