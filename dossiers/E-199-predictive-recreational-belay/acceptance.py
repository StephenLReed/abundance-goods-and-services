"""Audit independent safety evidence. These checks do not control climbing equipment."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class FieldCell:
    operator: str
    site: str
    region: str
    period: int
    original_eligible_approaches: int
    original_in_envelope_mechanical_requests: int
    mechanical_protection_delivered: int
    original_predictive_requests: int
    verified_qualified_predictive_use: int
    signed_public_price_and_approved_scope: bool
    at_least_eight_active_weeks: bool
    field_use_and_inspection_authority_verified: bool


@dataclass(frozen=True)
class PredictiveReview:
    independently_complete_benign_attempts: int
    original_benign_attempts: int
    certified_original_benign_alert_or_unnecessary_trigger_upper_count: int
    held_out_original_positive_hazards: int
    original_positives_in_frozen_representative_class: int
    qualifying_first_outputs_in_class: int
    natural_unsafe_episodes_covered_by_declared_class: Fraction
    two_independent_operators_and_locked_causal_stream_verified: bool
    blind_reference_and_prediction_uncertainty_audited: bool
    independent_latency_budget_verified: bool

    def qualifies(self):
        if (not 0<=self.certified_original_benign_alert_or_unnecessary_trigger_upper_count<=self.original_benign_attempts
                or not 0<=self.independently_complete_benign_attempts<=self.original_benign_attempts
                or not 0<=self.qualifying_first_outputs_in_class<=self.original_positives_in_frozen_representative_class
                <=self.held_out_original_positive_hazards or not 0<=self.natural_unsafe_episodes_covered_by_declared_class<=1):
            raise ValueError("Reconcile original natural, benign and held-out hazard frames.")
        return (self.independently_complete_benign_attempts>=2000 and self.held_out_original_positive_hazards>=200
                and self.original_positives_in_frozen_representative_class>0
                and 10*self.qualifying_first_outputs_in_class>=9*self.original_positives_in_frozen_representative_class
                and self.natural_unsafe_episodes_covered_by_declared_class>=Fraction(1,2)
                and 100*self.certified_original_benign_alert_or_unnecessary_trigger_upper_count<=self.original_benign_attempts
                and self.two_independent_operators_and_locked_causal_stream_verified
                and self.blind_reference_and_prediction_uncertainty_audited and self.independent_latency_budget_verified)


def timing_score(*, first_signed_output_before_lower_onset_ms, feature_to_onset_lower_ms,
                 measured_end_to_end_p95_ms, measurement_allowance_ms, locked_causal_and_independent):
    """Compare empirical timing evidence for the original preregistered risk class."""
    if min(measured_end_to_end_p95_ms, measurement_allowance_ms)<0:
        raise ValueError("Observed response and allowance must be nonnegative.")
    return (locked_causal_and_independent and first_signed_output_before_lower_onset_ms>=100
            and feature_to_onset_lower_ms>=measured_end_to_end_p95_ms+measurement_allowance_ms)


@dataclass(frozen=True)
class ProtectedLabReview:
    comparator_original_runs: int
    comparator_composite_events: int
    predictive_original_runs: int
    predictive_composite_events: int
    absolute_benefit_one_sided_lower: Fraction | None
    actual_early_protective_state_or_action_independently_verified: bool
    independent_randomized_matched_risk_and_backup_verified: bool
    no_component_excess_or_unresolved_serious_risk: bool

    def qualifies(self):
        c,t=self.comparator_original_runs,self.predictive_original_runs
        if not 0<=self.comparator_composite_events<=c or not 0<=self.predictive_composite_events<=t:
            raise ValueError("Preserve original randomized and adverse outcomes.")
        if min(c,t)==0 or not self.comparator_composite_events:
            return False
        ref, trial=Fraction(self.comparator_composite_events,c),Fraction(self.predictive_composite_events,t)
        bound=self.absolute_benefit_one_sided_lower
        if bound is not None and bound>ref-trial:
            raise ValueError("Lower absolute benefit cannot exceed the observed absolute difference.")
        return (5*trial<=4*ref and bound is not None and bound>0
                and self.actual_early_protective_state_or_action_independently_verified
                and self.independent_randomized_matched_risk_and_backup_verified
                and self.no_component_excess_or_unresolved_serious_risk)


@dataclass(frozen=True)
class SetupReview:
    original_unsafe_challenges: int
    timely_prevented_unsafe_exposure: int
    original_benign_starts: int
    avoidable_benign_stops: int
    independent_actual_access_gate_and_staff_verified: bool

    def qualifies(self):
        if not 0<=self.timely_prevented_unsafe_exposure<=self.original_unsafe_challenges or not 0<=self.avoidable_benign_stops<=self.original_benign_starts:
            raise ValueError("Validate original setup counts.")
        return (min(self.original_unsafe_challenges,self.original_benign_starts)>0
                and 20*self.timely_prevented_unsafe_exposure>=19*self.original_unsafe_challenges
                and 100*self.avoidable_benign_stops<=self.original_benign_starts
                and self.independent_actual_access_gate_and_staff_verified)


@dataclass(frozen=True)
class RecognitionReview:
    original_paired_hazard_events: int
    independently_ascertained_explicit_markers: int
    independently_verified_earlier_protection_vs_marker: int
    shadow_and_authorized_paired_runs_and_bounded_execution_verified: bool

    def qualifies(self):
        n=self.original_paired_hazard_events
        if not 0<=self.independently_verified_earlier_protection_vs_marker<=self.independently_ascertained_explicit_markers<=n:
            raise ValueError("Missing original marker occasions cannot qualify.")
        return (n>=100 and 20*self.independently_ascertained_explicit_markers>=19*n
                and 10*self.independently_verified_earlier_protection_vs_marker>=9*n
                and self.shadow_and_authorized_paired_runs_and_bounded_execution_verified)


def audit(rows, *, independently_frozen_eligible_counts, accredited_reactive_protection_and_fallback, prediction=None, lab=None,
          approved_version_same_as_field_service=False, setup=None, independently_qualified_lead_transfer=False,
          recognition=None, measured_independent_us_venue_reach=None, independently_verified_reactive_alternative=False):
    field=list(rows)
    keys={(r.operator,r.site,r.period) for r in field}
    original=Counter({(r.operator,r.site,r.period):r.original_eligible_approaches for r in field})
    venues={(r.site,r.operator,r.region) for r in field}
    operators={r.operator for r in field}
    if (len(keys)!=len(field) or len(venues)!=len({r.site for r in field})
            or any(r.period not in (1,2) or not 0<=r.mechanical_protection_delivered<=r.original_in_envelope_mechanical_requests<=r.original_eligible_approaches
                   or not 0<=r.verified_qualified_predictive_use<=min(r.original_predictive_requests,r.mechanical_protection_delivered)
                   or not r.original_predictive_requests<=r.original_eligible_approaches for r in field)):
        raise ValueError("Reconcile retained original approaches, validated scope and distinct delivery counts.")
    scope=(len(operators)>=2 and len(venues)>=16 and len({r.region for r in field})>=3
           and all(sum(o==op for _,o,_ in venues)>=5 for op in operators)
           and keys=={(o,s,b) for s,o,_ in venues for b in (1,2)} and original==independently_frozen_eligible_counts
           and all(r.signed_public_price_and_approved_scope and r.at_least_eight_active_weeks
                   and r.field_use_and_inspection_authority_verified and r.original_eligible_approaches>=20 for r in field)
           and all(sum(r.original_eligible_approaches for r in field if (r.operator,r.period)==(o,b))>=200
                   for o in operators for b in (1,2)))
    reactive=(scope and accredited_reactive_protection_and_fallback
              and all(r.original_in_envelope_mechanical_requests>0
                      and 10*r.mechanical_protection_delivered>=9*r.original_in_envelope_mechanical_requests for r in field))
    pre=bool(prediction and prediction.qualifies())
    physical=bool(pre and lab and lab.qualifies())
    proactive=sum(r.verified_qualified_predictive_use for r in field)
    requested=sum(r.original_predictive_requests for r in field)
    exact=(reactive and physical and approved_version_same_as_field_service and requested>0
           and 4*proactive>=3*sum(original.values()) and 10*proactive>=9*requested)
    return dict(ordinary_reactive=reactive,verified_setup=bool(reactive and setup and setup.qualifies()),
                qualified_prediction=pre,qualified_physical_benefit=physical,exact_indoor=exact,
                lead_style_extension=bool(exact and independently_qualified_lead_transfer),
                explicit_recognition_order=bool(exact and recognition and recognition.qualifies()),
                wider_scope=bool(exact and measured_independent_us_venue_reach is not None
                                 and Fraction(1,10)<=measured_independent_us_venue_reach<=1),
                ordered_reactive=reactive and not exact and independently_verified_reactive_alternative)
