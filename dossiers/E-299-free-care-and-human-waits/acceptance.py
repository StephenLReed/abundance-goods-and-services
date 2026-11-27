"""Check the original E-299 price, access and matched human queue ledgers."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction
from math import isfinite


@dataclass(frozen=True)
class MachineRequest:
    original_id: str
    household: str
    category: str
    first_request: datetime
    accepted_completion: datetime | None
    charges_cents: int | None
    independent_quality_approved: bool
    clinical_referral_required: bool

    def prompt(self):
        return (self.accepted_completion is not None and not self.clinical_referral_required
                and self.independent_quality_approved
                and timedelta(0) <= self.accepted_completion - self.first_request <= timedelta(hours=72))


@dataclass(frozen=True)
class HumanRequest:
    original_id: str
    household: str
    category: str
    optional: bool
    matched_condition_coverage_urgency_geography_and_hours: bool
    followup_resolved_by_30d: bool
    unable_to_book_by_30d: bool
    completed: bool


@dataclass(frozen=True)
class HouseholdReach:
    # Independent national estimates using the fixed occupied-household frame, including the uninsured.
    assessed_free_and_prompt_share: Fraction
    lower95_free_and_prompt: Fraction
    assessed_joint_share: Fraction | None
    lower95_joint: Fraction | None
    independently_verified_common_frame: bool
    upper95_joint: Fraction | None = None


def human_status(humans, median_wait_days, staffing_capacity_verified):
    """The median is externally estimated with the frozen censoring and completion rules."""
    comparable = [r for r in humans if r.optional and r.matched_condition_coverage_urgency_geography_and_hours]
    if not comparable or not staffing_capacity_verified:
        return None
    total = len(comparable)
    complete = sum(r.completed for r in comparable)
    known_unbooked = sum(r.followup_resolved_by_30d and r.unable_to_book_by_30d for r in comparable)
    unknown = sum(not r.followup_resolved_by_30d for r in comparable)
    median_test = median_wait_days is not None and isfinite(median_wait_days) and median_wait_days > 14
    if (median_test and 2*complete > total) or 4*known_unbooked >= total:
        return True
    if unknown and 4*(known_unbooked+unknown) >= total:
        return None
    return None if median_wait_days is None and 2*complete > total else False


def evaluate(machines, humans, reach, families, qualified_households, *, funded_enforceable_throughout_2036,
             household_member_entitlement_and_actual_access_verified, staffed_fallback_and_urgent_response,
             independent_machine_claims_and_quality_review, independent_human_matching_and_trace,
             independent_staffing_constraint, median_wait_days):
    machine, human = list(machines), list(humans)
    if (len({r.original_id for r in machine})!=len(machine) or len({r.original_id for r in human})!=len(human)
            or any(not r.original_id for r in machine+human)):
        raise ValueError("Preserve one verified first request per original episode and pathway.")
    service = [r for r in machine if r.household in qualified_households and r.category in families
               and r.first_request.year == 2036]
    prompt = {family: Fraction(sum(r.prompt() for r in service if r.category==family),
                               max(1,sum(r.category==family for r in service))) for family in families}
    zero = Fraction(sum(r.charges_cents==0 for r in service), max(1,len(service)))
    r = reach
    if not 0 <= r.lower95_free_and_prompt <= r.assessed_free_and_prompt_share <= 1:
        raise ValueError("Invalid national reach interval.")
    if (r.assessed_joint_share is None) != (r.lower95_joint is None) or (
        r.assessed_joint_share is not None and not 0 <= r.lower95_joint <= r.assessed_joint_share <= r.assessed_free_and_prompt_share
    ):
        raise ValueError("The required joint estimate must use the same fixed household frame.")
    if r.upper95_joint is not None and (r.assessed_joint_share is None or not r.assessed_joint_share <= r.upper95_joint <= 1):
        raise ValueError("Invalid joint coverage upper bound.")
    safe_price_service = (bool(qualified_households) and len(families)>=2 and funded_enforceable_throughout_2036
                          and household_member_entitlement_and_actual_access_verified and staffed_fallback_and_urgent_response
                          and independent_machine_claims_and_quality_review and r.independently_verified_common_frame
                          and zero>=Fraction(95,100) and all(frac>=Fraction(4,5) for frac in prompt.values())
                          and r.lower95_free_and_prompt>=Fraction(1,4))
    matched_human = [record for record in human if record.household in qualified_households and record.category in families]
    delay = human_status(matched_human, median_wait_days, independent_staffing_constraint) if independent_human_matching_and_trace else None
    conjunction = (safe_price_service and delay is True and r.lower95_joint is not None
                   and r.lower95_joint>=Fraction(1,4))
    delay_resolved_absent = (delay is False or (delay is True and r.upper95_joint is not None
                                               and r.upper95_joint < Fraction(1,4)))
    return dict(price_and_prompt=safe_price_service, charge_execution=zero, prompt_by_family=prompt,
                size_of_human_original_frame=len(matched_human),
                observed_human_delay=delay, exact_joint=conjunction,
                no_verified_matching_delay=safe_price_service and delay_resolved_absent,
                paired_reach_unresolved=safe_price_service and not conjunction and not delay_resolved_absent)


def ordered_narrower_coverage(exact_price_and_prompt, *, independently_qualified_narrower_scope,
                              enforceable_zero_charge, clinical_and_timing_qualified, lower95_households):
    return (exact_price_and_prompt is False and independently_qualified_narrower_scope and enforceable_zero_charge
            and clinical_and_timing_qualified and Fraction(1,4) <= lower95_households <= 1)
