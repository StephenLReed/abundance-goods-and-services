"""Audit local warning and independently acknowledged care referrals during loss of primary service."""

from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction


@dataclass(frozen=True)
class Household:
    original_id: str
    provider: str
    consenting: bool
    paid_or_publicly_supported: bool


@dataclass(frozen=True)
class WarningAudit:
    provider: str
    category: str
    original_positive: int
    valid_local_timely_seconds_60: int
    distinct_original_negative_person_days: int
    false_warning_days: int
    clustered_one_sided_upper95: Fraction | None
    independently_verified: bool
    prespecified_authorized_trigger_and_user_response: bool


@dataclass(frozen=True)
class ReferralAudit:
    provider: str
    original_id: str
    qualified_urgent_event: bool
    independent_channel_demonstrated: bool
    named_provider_acknowledgment: bool
    elapsed_since_trigger: timedelta | None

    def passes(self):
        return (self.independent_channel_demonstrated and self.named_provider_acknowledgment
                and self.elapsed_since_trigger is not None
                and timedelta(0) <= self.elapsed_since_trigger <= timedelta(minutes=5))


@dataclass(frozen=True)
class RealOutage:
    independent_site: str
    occurred_on: date
    duration: timedelta
    original_event_ids: frozenset[str]
    independently_verified_genuine: bool
    confirmed_original_clocks_and_handling: bool


def warning_passes(row):
    n, p = row.original_positive, row.valid_local_timely_seconds_60
    days, false = row.distinct_original_negative_person_days, row.false_warning_days
    if not 0 <= p <= n or not 0 <= false <= days:
        raise ValueError("Invalid original warning audit counts.")
    upper = row.clustered_one_sided_upper95
    return (n >= 50 and Fraction(p,n) >= Fraction(95,100) and days >= 300
            and upper is not None and Fraction(false,days) <= upper <= Fraction(1,100)
            and row.independently_verified and row.prespecified_authorized_trigger_and_user_response)


def evaluate(households, warning_rows, referrals, outages, *, provider_ids, categories,
             distinct_stratified_ordinary_homes, independently_verified_nonaffiliation_and_strata,
             minimum_primary_loss_by_provider, local_task_authority_status_and_actual_measurements_held,
             safe_authorized_observation_and_fallback, full_disconnect_local_warning_and_queue_or_user_action_verified,
             full_disconnect_actual_delivery_after_restoration_verified):
    homes, warnings, refs, actual = map(list,(households,warning_rows,referrals,outages))
    coverage = {h.original_id:h for h in homes}
    cells = {(r.provider,r.category):r for r in warnings}
    if (len(coverage)!=len(homes) or len(cells)!=len(warnings)
            or len({r.original_id for r in refs})!=len(refs)
            or any(not h.original_id or h.provider not in provider_ids for h in homes)
            or any(not r.original_id or r.provider not in provider_ids for r in refs)):
        raise ValueError("Use unique original households, warning strata and referrals.")
    cohort = [h for h in homes if h.consenting and h.paid_or_publicly_supported]
    cohort_providers = {h.provider for h in cohort}
    cohort_pass = (len(cohort)>=1000 and 100<=distinct_stratified_ordinary_homes<=len(cohort)
                   and len(cohort_providers)>=2 and independently_verified_nonaffiliation_and_strata)
    qualified_outage = (all(minimum_primary_loss_by_provider.get(p,timedelta(0))>=timedelta(hours=72)
                            for p in provider_ids) and local_task_authority_status_and_actual_measurements_held)
    required = {(p,c) for p in provider_ids for c in categories}
    warning_pass = len(categories)>=2 and required<=cells.keys() and all(warning_passes(cells[k]) for k in required)
    eligible = [r for r in refs if r.qualified_urgent_event]
    referral_rate = Fraction(sum(r.passes() for r in eligible),len(eligible)) if eligible else None
    referral_pass = referral_rate is not None and referral_rate>=Fraction(9,10)
    exact = cohort_pass and qualified_outage and warning_pass and referral_pass and safe_authorized_observation_and_fallback
    completely_offline = (full_disconnect_local_warning_and_queue_or_user_action_verified
                          and full_disconnect_actual_delivery_after_restoration_verified)
    genuine = [r for r in actual if 2035<=r.occurred_on.year<=2036 and r.duration>=timedelta(hours=6)
               and r.independently_verified_genuine and r.confirmed_original_clocks_and_handling]
    genuine_events = set().union(*(r.original_event_ids for r in genuine))
    genuine_confirmation = (exact and len({r.independent_site for r in genuine if r.independent_site})>=2
                            and len(genuine_events)>=10)
    return dict(exact=exact, original_households=len(cohort), sample_and_coverage=cohort_pass,
                warning_gate=warning_pass, live_referral_rate=referral_rate,
                full_disconnect_separate=completely_offline, real_outage_extension=genuine_confirmation)


def ordered_staffed_device(exact_result, *, comparable_warning_and_receipt_scope_verified, actually_in_use):
    return exact_result is False and comparable_warning_and_receipt_scope_verified and actually_in_use
