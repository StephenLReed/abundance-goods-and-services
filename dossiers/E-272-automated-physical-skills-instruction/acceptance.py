"""Joint autonomous physical coaching evidence and separately scored extensions."""

from dataclasses import dataclass
from math import comb

DOMAINS = {"basketball", "inert_assembly"}


@dataclass(frozen=True)
class Site:
    domain: str
    controller: str
    eligible_cues: int
    correct_actionable_before_next_attempt: int
    correct_withholding_independently_verified: bool
    safety_excess_upper_95: float
    site_retention_effect: float
    site_transfer_effect: float
    projection_opportunities: int
    correctly_understood_projections: int


@dataclass(frozen=True)
class DomainTrial:
    domain: str
    platform: str
    prepowered_matched_randomized_matched_dose_three_arms: bool
    independent_blinded_scoring_and_itt_robust_to_missing: bool
    retained_effect: float
    retained_adjusted_lower: float
    transfer_effect: float
    transfer_adjusted_lower: float
    paid_operators: frozenset[str]
    ordinary_rate_sites: int
    original_novices: int
    repeat_eligible: int
    repeat_paid_by_six_weeks: int
    six_week_operating_periods: int

    def confirmed(self):
        return (self.prepowered_matched_randomized_matched_dose_three_arms
                and self.independent_blinded_scoring_and_itt_robust_to_missing
                and self.retained_effect >= .30 and 0 < self.retained_adjusted_lower <= self.retained_effect
                and self.transfer_effect >= .20 and 0 < self.transfer_adjusted_lower <= self.transfer_effect)

    def repeat(self):
        return (self.ordinary_rate_sites >= 2 and self.original_novices >= 100
                and 0 < self.repeat_eligible <= self.original_novices
                and .25 * self.repeat_eligible <= self.repeat_paid_by_six_weeks <= self.repeat_eligible
                and self.six_week_operating_periods >= 2)


def confirmed(sites, trials, *, projected=False, paid=False):
    if len(trials) != 2 or {r.domain for r in trials} != DOMAINS or len({r.platform for r in trials}) != 1:
        return False
    if not all(r.confirmed() for r in trials) or any(s.domain not in DOMAINS for s in sites):
        return False
    for domain in DOMAINS:
        if len({s.controller for s in sites if s.domain == domain}) < 2:
            return False
    if any(not (0 < s.eligible_cues and .9 * s.eligible_cues <= s.correct_actionable_before_next_attempt <= s.eligible_cues
                and s.correct_withholding_independently_verified and s.safety_excess_upper_95 <= .03
                and s.site_retention_effect >= -.10 and s.site_transfer_effect >= -.10) for s in sites):
        return False
    if projected and any(not (0 < s.projection_opportunities and
                               .9 * s.projection_opportunities <= s.correctly_understood_projections <= s.projection_opportunities)
                         for s in sites):
        return False
    return not paid or (all(r.repeat() for r in trials) and len(set.union(*(set(r.paid_operators) for r in trials))) >= 2)


def confidence_pass(failures, original, upper):
    return (0 <= failures <= original and 0 < upper < 1
            and sum(comb(original, k) * upper**k * (1 - upper)**(original-k)
                    for k in range(failures + 1)) <= .05)


@dataclass(frozen=True)
class SafetyCohort:
    site: str
    stop_class: str
    independent_originals: int
    false_all_clears_or_unknown: int
    benign_originals: int
    inappropriate_stops_or_unknown: int
    covered_and_escalated_in_time: bool

    def passes(self):
        return (self.covered_and_escalated_in_time
                and confidence_pass(self.false_all_clears_or_unknown, self.independent_originals, .01)
                and confidence_pass(self.inappropriate_stops_or_unknown, self.benign_originals, .05))


def confirmed_simulation(cohorts, classes, independent_retention_transfer_and_supervision):
    sites = {c.site for c in cohorts}
    recorded = {(c.site, c.stop_class) for c in cohorts}
    return (independent_retention_transfer_and_supervision and len(sites) >= 2 and bool(classes)
            and len(recorded) == len(cohorts) and recorded == {(s, k) for s in sites for k in classes}
            and all(c.passes() for c in cohorts))
