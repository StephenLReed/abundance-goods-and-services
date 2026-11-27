"""Independent checks for private delivery, original assay agreement and dating."""

from dataclasses import dataclass
from datetime import date, datetime
from math import sqrt
import re

CUTOFF = date(2036,9,30)
REQUIRED_PRIVACY_PROBES = frozenset(("notification_preview","shared_display","other_household_account",
                                    "third_party_processing","proxy_activation","proxy_revocation"))


def wilson_lower(successes,count):
    if not count:
        return 0.0
    z=1.959963984540054
    r=successes/count
    return (r+z*z/(2*count)-z*sqrt((r*(1-r)+z*z/(4*count))/count))/(1+z*z/count)


@dataclass(frozen=True)
class Episode:
    identifier: str
    assay_finalized: datetime | None
    delivered: datetime | None
    patient_authenticated: bool
    actual_correct_controlled_recipient: bool
    index: str
    reference: str
    reference_within_24_hours: bool
    discordance_adjudicated: bool
    gestational_day_reference: int | None = None
    gestational_day_index: int | None = None
    dated_independently: bool = False
    confirmed_transient_biochemical: bool = False

    def delivered_privately(self):
        return bool(self.assay_finalized and self.delivered and self.patient_authenticated
                    and self.actual_correct_controlled_recipient and self.index in {"positive","negative"}
                    and self.assay_finalized<=self.delivered
                    and self.assay_finalized.date()==self.delivered.date()<=CUTOFF)

    def reference_eligible(self):
        return self.reference_within_24_hours and self.discordance_adjudicated

    def week_window(self,low,high):
        return self.dated_independently and self.gestational_day_reference is not None and low<=self.gestational_day_reference<=high


@dataclass(frozen=True)
class Setting:
    operator: str
    ordinary_full_quarters: tuple[str,...]
    cases: tuple[Episode,...]
    independent_privacy_probes_passed: frozenset[str]
    legally_operated_with_audited_original_denominator: bool
    excludes_ordinary_readable_operator_access: bool = False
    independently_validated_dating_method: bool = True

    def independently_eligible(self):
        return (self.legally_operated_with_audited_original_denominator
                and len({q for q in self.ordinary_full_quarters if re.fullmatch(r"[0-9]{4}-Q[1-4]",q) and q <= "2036-Q3"})>=2
                and len({e.identifier for e in self.cases})==len(self.cases)
                and REQUIRED_PRIVACY_PROBES<=self.independent_privacy_probes_passed
                and sum(e.delivered_privately() for e in self.cases)>=100
                and all(not e.delivered or e.actual_correct_controlled_recipient for e in self.cases))


def initial_score(settings):
    episodes=tuple(e for facility in settings for e in facility.cases)
    positive=tuple(e for e in episodes if e.reference=="positive" and e.reference_eligible()
                   and not e.confirmed_transient_biochemical and e.week_window(35,55))
    negative=tuple(e for e in episodes if e.reference=="negative" and e.reference_eligible()
                   and not e.confirmed_transient_biochemical)
    pos_good=sum(e.index=="positive" and e.delivered_privately() for e in positive)
    neg_good=sum(e.index=="negative" and e.delivered_privately() for e in negative)
    early=tuple(e for e in episodes if e.reference=="positive" and e.reference_eligible()
                and e.index=="positive" and e.delivered_privately() and e.week_window(28,55)
                and not e.confirmed_transient_biochemical)
    dated=tuple(e for e in early if e.week_window(49,55))
    within_week=sum(e.gestational_day_index is not None
                    and abs(e.gestational_day_reference-e.gestational_day_index)<=7 for e in dated)
    unknown=tuple(e for e in episodes if not e.confirmed_transient_biochemical
                  and (e.reference not in {"positive","negative"} or not e.reference_eligible()))
    possible_positive_errors=sum(not (e.index=="positive" and e.delivered_privately()) for e in unknown)
    possible_negative_errors=sum(not (e.index=="negative" and e.delivered_privately()) for e in unknown)
    same=sum(e.delivered_privately() for e in episodes)
    privacy=(len({s.operator for s in settings})>=2 and all(s.independently_eligible() for s in settings)
             and len({e.identifier for e in episodes})==len(episodes))
    core=(privacy and same>=1000 and len(early)>=100 and len(positive)>=150 and len(negative)>=300
          and pos_good>=.95*len(positive) and neg_good>=.99*len(negative)
          and wilson_lower(pos_good,len(positive))>=.90 and wilson_lower(neg_good,len(negative))>=.97)
    return dict(original_attempts=len(episodes),qualified_deliveries=same,early_disclosures=len(early),
                week_four_disclosures=sum(e.week_window(28,34) for e in early),positive_comparison=len(positive),
                negative_comparison=len(negative),positives_agree=pos_good,negatives_agree=neg_good,
                week_seven_with_date=len(dated),within_one_week=within_week,privacy=privacy,core=core,
                positive_lower=wilson_lower(pos_good,len(positive)),negative_lower=wilson_lower(neg_good,len(negative)),
                unknown_reference=len(unknown),
                worst_positive_lower=wilson_lower(pos_good,len(positive)+possible_positive_errors),
                worst_negative_lower=wilson_lower(neg_good,len(negative)+possible_negative_errors),
                cohort_patient_only=core and all(s.excludes_ordinary_readable_operator_access for s in settings),
                seven_week_dating=(core and all(s.independently_validated_dating_method for s in settings)
                                    and len(dated)>=30 and within_week>=.90*len(dated)))


@dataclass(frozen=True)
class PromptStudy:
    positive_intervals: int
    verified_prompts_one_to_seven_days_early: int
    negative_intervals: int
    false_prompts: int
    unverified_negatives: int
    reference_ascertained_without_relying_on_prompt: bool
    independent_opt_in_and_privacy: bool

    def passes(self, adverse=False):
        false = self.false_prompts + (self.unverified_negatives if adverse else 0)
        return (self.positive_intervals>=150 and self.negative_intervals>=300
                and 0<=self.verified_prompts_one_to_seven_days_early<=self.positive_intervals
                and 0<=self.false_prompts+self.unverified_negatives<=self.negative_intervals
                and self.verified_prompts_one_to_seven_days_early>=.80*self.positive_intervals
                and false<=.02*self.negative_intervals
                and self.reference_ascertained_without_relying_on_prompt and self.independent_opt_in_and_privacy)


@dataclass(frozen=True)
class WearableStudy:
    intended_days: int
    paired_and_valid_days: int
    distinct_negative_intervals: int
    false_negative_interval_positive_verdicts: int
    unresolved_negative_intervals: int
    validated_hcg_detected_on_body: bool
    enrolled_seven_day_intervals_preserved: bool
    preauthorized_pregnancy_monitoring: bool
    ordinary_use_and_agreement: bool
    approved_clinical_scope: bool
    calf_intact_skin_without_separate_sample: bool

    def passes(self, track="body", adverse=False):
        false = self.false_negative_interval_positive_verdicts
        if adverse:
            false += self.unresolved_negative_intervals
        return (self.intended_days>=7*self.distinct_negative_intervals
                and .85*self.intended_days<=self.paired_and_valid_days<=self.intended_days
                and self.distinct_negative_intervals>=300
                and 0<=self.false_negative_interval_positive_verdicts+self.unresolved_negative_intervals
                <=self.distinct_negative_intervals and false<=.01*self.distinct_negative_intervals
                and self.validated_hcg_detected_on_body and self.enrolled_seven_day_intervals_preserved
                and self.preauthorized_pregnancy_monitoring and self.ordinary_use_and_agreement
                and self.approved_clinical_scope and (track=="body" or self.calf_intact_skin_without_separate_sample))
