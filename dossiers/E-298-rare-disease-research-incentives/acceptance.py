"""Audit the frozen research cohort and three ordered E-298 findings."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

OPEN = date(2034, 1, 1)
ENTRY_CUT = date(2035, 9, 30)
END = date(2036, 12, 31)


@dataclass(frozen=True)
class Proposal:
    original_id: str
    diagnosis: str
    independent_institute: str
    population_us: int
    eligibility: date
    arm: str
    eligibility_verified: bool = False
    original_package_frozen: bool = False
    lawful_start_verified: bool = False
    milestone_on: date | None = None
    original_package_fraction: Fraction = Fraction(0)

    def eligible(self):
        return (bool(self.original_id and self.diagnosis and self.independent_institute)
                and 0 < self.population_us < 200_000 and OPEN <= self.eligibility <= ENTRY_CUT
                and self.eligibility_verified and self.original_package_frozen)

    def started(self):
        year, month, day = self.eligibility.year + 1, self.eligibility.month, self.eligibility.day
        anniversary = date(year, month, min(day, monthrange(year, month)[1]))
        return (self.lawful_start_verified and self.milestone_on is not None
                and self.eligibility <= self.milestone_on <= min(anniversary, END)
                and Fraction(1, 10) <= self.original_package_fraction <= 1)


@dataclass(frozen=True)
class Allocation:
    award_id: str
    original_id: str
    awarded_on: date
    signed_incremental_research_usd: int
    evidence_verified: bool
    compute_realized_on: date | None = None
    actual_days: int = 0
    paid_research_usd: int = 0
    material_execution_verified: bool = False
    access_reason: str = ""

    def usable(self):
        return (self.compute_realized_on is not None
                and self.awarded_on <= self.compute_realized_on <= END
                and self.actual_days > 0 and self.paid_research_usd > 0
                and self.material_execution_verified and bool(self.access_reason.strip()))


@dataclass(frozen=True)
class BroadInference:
    frozen_design_id: str
    reported_counts: tuple[int, int, int, int]
    one_sided_95_lower: Fraction
    independent_cluster_aware_review: bool


@dataclass(frozen=True)
class ComputeInference:
    frozen_stratum_id: str
    linked_bottleneck_ids: frozenset[str]
    early_original: int
    early_started: int
    deferred_original: int
    deferred_started: int
    # Policy-exposed original proposals in the stratum on the broad treatment scale.
    exposed_policy_ids: frozenset[str]
    one_sided_95_lower: Fraction
    independently_verified: bool
    randomized_or_staggered: bool
    comparable_cash_ethics_data_scope: bool
    one_sided_95_upper: Fraction | None = None


@dataclass(frozen=True)
class BoardProof:
    authority_from: date
    related_cycle_start_dates: tuple[date, ...]
    independently_verified_exact_e039_and_cohort_effect: bool


def cohort_counts(cohort):
    treatment = [p for p in cohort if p.arm == "programme"]
    control = [p for p in cohort if p.arm == "comparator"]
    return len(treatment), sum(p.started() for p in treatment), len(control), sum(p.started() for p in control)


def compute_share(cohort_by_id, inference, broad_gain, treatment_size):
    if (inference is None or broad_gain <= 0 or not inference.frozen_stratum_id
            or not inference.independently_verified or not inference.randomized_or_staggered
            or not inference.comparable_cash_ethics_data_scope):
        return None
    ids = inference.linked_bottleneck_ids
    exposed = inference.exposed_policy_ids
    if (not exposed or not exposed <= ids or not ids <= cohort_by_id.keys()
            or any(cohort_by_id[key].arm != "programme" for key in exposed)
            or inference.early_original + inference.deferred_original != len(ids)
            or not (0 < inference.early_original and 0 <= inference.early_started <= inference.early_original
                    and 0 < inference.deferred_original and 0 <= inference.deferred_started <= inference.deferred_original)):
        return None
    subgroup_gain = (Fraction(inference.early_started, inference.early_original)
                     - Fraction(inference.deferred_started, inference.deferred_original))
    ratio_scale = Fraction(len(exposed), 1) / (broad_gain * treatment_size)
    point_share = max(Fraction(0), subgroup_gain) * ratio_scale
    upper = inference.one_sided_95_upper
    if 0 < inference.one_sided_95_lower <= subgroup_gain:
        if upper is not None and subgroup_gain <= upper <= 1:
            return point_share, upper * ratio_scale
        return point_share, None
    if upper is not None and max(Fraction(0), subgroup_gain) <= upper <= 1:
        return None, upper * ratio_scale
    return None


def evaluate(cohort, allocations, broad, compute=None, board=None, operative_grant_or_incentive=False,
             independently_audited_grants_without_material_compute=False):
    records = list(cohort)
    allocation_records = list(allocations)
    by_id = {p.original_id: p for p in records}
    if (len(by_id) != len(records) or any(not p.eligible() for p in records)
            or any(p.arm not in {"programme", "comparator"} for p in records)
            or len({a.award_id for a in allocation_records}) != len(allocation_records)
            or any(not a.award_id or a.original_id not in by_id for a in allocation_records)):
        raise ValueError("Reconcile duplicate, unidentified or out-of-scope ledger entries against the frozen intake.")
    denominator = (len(records) >= 100 and len({p.diagnosis for p in records}) >= 10
                   and len({p.independent_institute for p in records}) >= 10)
    counts = cohort_counts(records)
    nt, st, nc, sc = counts
    gain = Fraction(st, nt) - Fraction(sc, nc) if nt and nc else Fraction(0)
    relative = gain / Fraction(sc, nc) if sc else None
    broad_effect = (denominator and gain >= Fraction(1, 10) and relative is not None
                    and relative >= Fraction(3, 10) and bool(broad.frozen_design_id)
                    and broad.reported_counts == counts and broad.independent_cluster_aware_review
                    and 0 < broad.one_sided_95_lower <= gain)

    valid = [a for a in allocation_records if a.evidence_verified
             and by_id[a.original_id].arm == "programme"
             and by_id[a.original_id].eligibility <= a.awarded_on <= END]
    cash = [a for a in valid if a.signed_incremental_research_usd > 0]
    cash_years = {a.awarded_on.year for a in cash}
    funding = sum(a.signed_incremental_research_usd for a in cash)
    usable = [a for a in valid if a.usable()]
    usable_years = {a.compute_realized_on.year for a in usable}
    usable_originals = len({a.original_id for a in usable})
    sustained = funding >= 10_000_000 and len(cash_years & usable_years) >= 2 and usable_originals >= 25
    attribution = compute_share(by_id, compute, gain, nt)
    attributable, attributable_upper = attribution if attribution is not None else (None, None)
    main = sustained and broad_effect and attributable is not None and attributable >= Fraction(1, 4)

    first_award = min((a.awarded_on for a in valid), default=None)
    qualified_board = (main and board is not None and first_award is not None
                       and board.independently_verified_exact_e039_and_cohort_effect
                       and OPEN <= first_award and board.authority_from < first_award
                       and len({d.year for d in board.related_cycle_start_dates
                                if max(OPEN, board.authority_from) <= d <= END}) >= 2)
    # A missing or confounded compute analysis stays unresolved for the ordered grant finding.
    verified_no_material_compute = (
        independently_audited_grants_without_material_compute and not usable
    ) or (attributable_upper is not None and attributable_upper < Fraction(1, 4))
    grant_led = not main and broad_effect and operative_grant_or_incentive and verified_no_material_compute
    return dict(original_counts=counts, signed_incremental_research_usd=funding,
                usable_distinct_originals=usable_originals, dual_years=sorted(cash_years & usable_years),
                absolute_gain=gain, relative_gain=relative, compute_attributable_share=attributable,
                sustained_dual_resources=sustained, comparative_effect=broad_effect, broad_qualified=main,
                exact_board=qualified_board, ordered_grant_led=grant_led,
                compute_attribution_unresolved=attributable is None and not verified_no_material_compute)
