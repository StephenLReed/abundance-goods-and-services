"""Check matched freight adoption, worker hours and original paid transitions."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

OBS_YEARS = (2035, 2036)
REVIEW_CUT = date(2038, 9, 30)
ROLE_TYPES = frozenset({"remote_oversight", "field_maintenance"})


@dataclass(frozen=True)
class LaneYear:
    operator: str
    lane: str
    year: int
    driverless_laden_miles: int
    driverless_eligible_loaded_ton_miles: int
    original_eligible_loaded_ton_miles: int
    ordinary_paid_and_driverless_proof: bool | None


@dataclass(frozen=True)
class SafetyAudit:
    original_network_fields_and_timing_verified: bool
    comparator_on_time_share: Fraction
    actual_on_time_share: Fraction
    upper95_serious_collision_rate_ratio: Fraction | None
    independent_matched_exposure_and_crash_review: bool


@dataclass(frozen=True)
class WorkAudit:
    verified_comparator_hours_per_1000_ton_miles: Fraction
    observed_driver_hours_per_1000_ton_miles: Fraction
    total_loaded_ton_miles_same_evaluation_frame: int
    actual_new_remote_and_field_paid_hours: Fraction
    one_sided_lower_reduction_hours_per_1000: Fraction | None
    comparable_lanes_and_direct_attribution: bool


@dataclass(frozen=True)
class OriginalWorker:
    private_original_id: str
    displaced_on: date
    status_verified: bool
    new_role: str = ""
    paid_role_started: date | None = None
    paid_work_verified_through: date | None = None
    comparable_hourly_pay_ratio_2026: Fraction | None = None
    continuous_paid_role_and_verified_network: bool = False


def plus_months(original, months):
    year, month = divmod(original.month - 1 + months, 12)
    year, month = original.year + year, month + 1
    return date(year, month, min(original.day, monthrange(year, month)[1]))


def transition(row):
    if not row.status_verified:
        return None
    started = row.paid_role_started
    if (row.new_role not in ROLE_TYPES or started is None or not row.continuous_paid_role_and_verified_network
            or not row.displaced_on <= started <= plus_months(row.displaced_on, 12)):
        return False
    if row.comparable_hourly_pay_ratio_2026 is None or row.paid_work_verified_through is None:
        return None
    return (plus_months(started, 6) <= min(REVIEW_CUT, row.paid_work_verified_through)
            and row.comparable_hourly_pay_ratio_2026 >= Fraction(4, 5))


def all_gates(statuses):
    statuses = tuple(statuses)
    return False if False in statuses else None if None in statuses else True


def safety_status(safety):
    audited_rates = (safety.comparator_on_time_share, safety.actual_on_time_share)
    if any(not 0 <= rate <= 1 for rate in audited_rates):
        raise ValueError("Observed appointment rates must be proportions.")
    if not safety.original_network_fields_and_timing_verified or safety.comparator_on_time_share == 0:
        return None
    if safety.actual_on_time_share < Fraction(95, 100) * safety.comparator_on_time_share:
        return False
    upper = safety.upper95_serious_collision_rate_ratio
    if not safety.independent_matched_exposure_and_crash_review or upper is None:
        return None
    if upper <= 0:
        raise ValueError("A verified upper rate ratio must be positive.")
    return upper <= Fraction(6, 5)


def commercial_status(rows, operators, lanes, scope_verified):
    keys = [(r.operator, r.lane, r.year) for r in rows]
    expected = {(p, l, y) for p in operators for l in lanes for y in OBS_YEARS}
    if len(keys) != len(set(keys)) or set(keys) - expected:
        raise ValueError("Reconcile each original operator, independent lane and year.")
    if not scope_verified or len(operators) < 2 or len(lanes) < 2 or set(keys) != expected:
        return None
    if any(not 0 <= r.driverless_eligible_loaded_ton_miles <= r.original_eligible_loaded_ton_miles
           or r.driverless_laden_miles < 0 for r in rows):
        raise ValueError("Invalid original loaded mileage or ton-mile ledger.")
    if any(not r.original_eligible_loaded_ton_miles for r in rows):
        return None
    if any(r.ordinary_paid_and_driverless_proof is False
           or 10*r.driverless_eligible_loaded_ton_miles < r.original_eligible_loaded_ton_miles for r in rows):
        return False
    if any(sum(r.driverless_laden_miles for r in rows if r.operator == p and r.year == y) < 100_000
           for p in operators for y in OBS_YEARS):
        return False
    return all_gates(r.ordinary_paid_and_driverless_proof for r in rows)


def hour_status(work):
    baseline = work.verified_comparator_hours_per_1000_ton_miles
    reduction = baseline - work.observed_driver_hours_per_1000_ton_miles
    lost_hours = reduction*Fraction(work.total_loaded_ton_miles_same_evaluation_frame, 1000)
    lower = work.one_sided_lower_reduction_hours_per_1000
    if (not work.comparable_lanes_and_direct_attribution or baseline <= 0
            or work.total_loaded_ton_miles_same_evaluation_frame <= 0):
        return None, None
    if work.observed_driver_hours_per_1000_ton_miles < 0 or work.actual_new_remote_and_field_paid_hours < 0:
        raise ValueError("Observed hours must be nonnegative.")
    if reduction < baseline/5 or work.actual_new_remote_and_field_paid_hours < lost_hours/4:
        return False, lost_hours
    if lower is None:
        return None, lost_hours
    if lower > reduction:
        raise ValueError("Lower reduction bound exceeds the observed reduction.")
    return lower > 0, lost_hours


def worker_status(workers, original_roster_audited):
    ids = [r.private_original_id for r in workers]
    if len(ids) != len(set(ids)) or any(not worker for worker in ids):
        raise ValueError("Reconcile each original worker once.")
    if any(r.displaced_on.year not in OBS_YEARS for r in workers):
        raise ValueError("Separate displacement outside the original observation years.")
    if not workers or not original_roster_audited:
        return None, None
    statuses = list(map(transition, workers))
    low = Fraction(statuses.count(True), len(workers))
    high = low + Fraction(statuses.count(None), len(workers))
    return (True if low >= Fraction(1, 5) else False if high < Fraction(1, 5) else None), (low, high)


def evaluate(rows, safety, work, workers, *, operators, lanes, independent_markets_and_operators_verified,
             original_worker_census_verified, alternate_same_volume_compliance_and_safety_verified=False,
             alternate_regular_drivers_and_audited_assist_reuse=False):
    commercial = commercial_status(list(rows), operators, lanes, independent_markets_and_operators_verified)
    reliability = safety_status(safety)
    hours, lost = hour_status(work)
    paid, bounds = worker_status(list(workers), original_worker_census_verified)
    scale = all_gates((commercial, reliability))
    substitution = all_gates((commercial, reliability, hours))
    exact = all_gates((substitution, paid))
    alternate = (exact is False and alternate_same_volume_compliance_and_safety_verified
                 and alternate_regular_drivers_and_audited_assist_reuse)
    return dict(exact=exact, repeated_commercial_scale_and_reliability=scale,
                attributed_labor_hours_gate=substitution, verified_lost_hours=lost, worker_transition_gate=paid,
                lower_and_upper_transition_share=bounds, ordered_mixed=alternate)
