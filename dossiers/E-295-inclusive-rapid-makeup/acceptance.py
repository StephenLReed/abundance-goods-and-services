"""Audit inclusive Compact performance and distinct adult use in all three original blocks."""

from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

TONES = frozenset(range(1,11))
END = date(2036,12,31)
FROZEN_BLOCK_ORIGIN = END + timedelta(days=1) - timedelta(days=90)
SCORED_GROUPS = {"women", "men"}


@dataclass(frozen=True)
class ToneAttempt:
    original_participant: str
    tone: int
    style: str
    eligible_original_adult: bool
    observed_actual_end_to_end_seconds: Fraction | None
    original_shade_available: bool
    physically_verified_five_regions_appearance_and_wear: bool
    individual_authorized_safety_verified: bool

    def passes(self, cutoff):
        seconds = self.observed_actual_end_to_end_seconds
        return (self.eligible_original_adult and seconds is not None and 0 <= seconds <= cutoff
                and self.original_shade_available and self.physically_verified_five_regions_appearance_and_wear
                and self.individual_authorized_safety_verified)


@dataclass(frozen=True)
class ToneReview:
    tone: int
    frozen_original_ids: frozenset[str]
    simultaneous_one_sided_lower95_rate: Fraction | None
    matched_standardized_difference: Fraction
    simultaneous_one_sided_lower95_difference: Fraction | None
    independent_common_style_and_covariate_review: bool


@dataclass(frozen=True)
class PaidUse:
    event_id: str
    used_on: date
    same_qualifying_device_and_look_scope: bool
    paid_purchase_or_service_and_actual_application_verified: bool


@dataclass(frozen=True)
class AdultSurveyRecord:
    private_original_id: str
    self_described_group: str
    original_positive_weight: Fraction
    actual_uses: tuple[PaidUse,...]

    def verified_monthly(self):
        blocks = {(use.used_on-FROZEN_BLOCK_ORIGIN).days//30 for use in self.actual_uses
                  if use.same_qualifying_device_and_look_scope
                  and use.paid_purchase_or_service_and_actual_application_verified
                  and FROZEN_BLOCK_ORIGIN <= use.used_on <= END}
        return blocks == {0,1,2}


@dataclass(frozen=True)
class PopulationReview:
    self_described_group: str
    all_original_survey_ids: frozenset[str]
    independently_verified_representative_all_adults_and_nonusers: bool
    independently_verified_opt_in_event_linkage: bool
    lower_one_sided_95: Fraction | None


def all_gates(statuses):
    states = list(statuses)
    return False if False in states else None if None in states else True


def quality_status(attempts, reviews, style_families, cutoff):
    if len(style_families)!=3 or any(r.tone not in TONES or r.style not in style_families for r in attempts):
        raise ValueError("Use the ten original tones and three frozen style families.")
    if (len({x.original_participant for x in attempts}) != len(attempts)
            or any(not x.original_participant or not x.eligible_original_adult for x in attempts)
            or len({r.tone for r in reviews})!=len(reviews)
            or any(r.tone not in TONES for r in reviews)):
        raise ValueError("Reconcile original unique adult attempts and their adjudications.")
    by_tone = {r.tone:r for r in reviews}
    detail = {}
    for tone in sorted(TONES):
        group = [row for row in attempts if row.tone==tone]
        review = by_tone.get(tone)
        proportion = Fraction(sum(p.passes(cutoff) for p in group),len(group)) if group else None
        status = None
        if (len(group)>=120 and {row.style for row in group}==style_families and review is not None
                and review.frozen_original_ids=={x.original_participant for x in group}
                and review.independent_common_style_and_covariate_review):
            rate,lower = review.simultaneous_one_sided_lower95_rate,review.simultaneous_one_sided_lower95_difference
            if rate is not None and lower is not None:
                if not 0<=rate<=proportion or not -1<=lower<=review.matched_standardized_difference<=1:
                    raise ValueError("The lower bounds must be compatible with the original observed estimates.")
                status = (proportion>=Fraction(9,10) and rate>=Fraction(17,20)
                          and review.matched_standardized_difference>=-Fraction(1,20) and lower>=-Fraction(1,20))
        detail[tone] = {"original_count":len(group), "original_pass_share":proportion, "tone_qualified":status}
    return all_gates(p["tone_qualified"] for p in detail.values()), detail


def national_prevalence(records, reviews):
    event_ids = [event.event_id for p in records for event in p.actual_uses]
    person_ids = [p.private_original_id for p in records]
    if (len(set(person_ids))!=len(records) or len(set(event_ids))!=len(event_ids)
            or any(not person for person in person_ids) or any(not event for event in event_ids)
            or any(p.original_positive_weight<=0 for p in records)
            or len({r.self_described_group for r in reviews})!=len(reviews)):
        raise ValueError("Reconcile unique users, original survey weights and use events.")
    result = {}
    by_group = {r.self_described_group:r for r in reviews}
    for gender in sorted(SCORED_GROUPS):
        base = [p for p in records if p.self_described_group == gender]
        all_weight = sum(p.original_positive_weight for p in base)
        point = (Fraction(sum(p.original_positive_weight for p in base if p.verified_monthly()),all_weight)
                 if all_weight else None)
        review = by_group.get(gender)
        lower = None
        if (base and review and review.all_original_survey_ids=={p.private_original_id for p in base}
                and review.independently_verified_representative_all_adults_and_nonusers
                and review.independently_verified_opt_in_event_linkage):
            lower = review.lower_one_sided_95
            if lower is not None and not 0<=lower<=point:
                raise ValueError("Population lower bound exceeds the original linked estimate.")
        result[gender] = {"weighted_original_prevalence":point,"one_sided_lower95":lower,
                          "national_threshold":lower>=Fraction(1,100) if lower is not None else None}
    return all_gates(row["national_threshold"] for row in result.values()), result


def evaluate(attempts, reviews, survey, population_reviews, *, style_families, independently_verified_qualified_paid_device_at_clock,
             original_eye_airway_and_inclusion_audit_verified, cutoff=60):
    if cutoff not in (5,60,120):
        raise ValueError("Only the original timings and the staged comparator are scored.")
    quality, details = quality_status(list(attempts),list(reviews),style_families,cutoff)
    prevalence, population = national_prevalence(list(survey),list(population_reviews))
    parity = all_gates((independently_verified_qualified_paid_device_at_clock,quality,original_eye_airway_and_inclusion_audit_verified))
    return dict(clock_seconds=cutoff,qualified_parity=parity,dual_national_lower_certified=prevalence,
                scored_outcome=all_gates((parity,prevalence)),tone_details=details,population_details=population)


def ordered_staged_alternative(main_result, compatible_staged_result):
    return main_result is False and compatible_staged_result is True
