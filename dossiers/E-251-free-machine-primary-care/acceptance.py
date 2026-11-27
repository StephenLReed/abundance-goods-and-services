"""Audit E-251’s separate resident, household, clinical and referral requirements."""

from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

REGIONS = frozenset(("New England", "Middle Atlantic", "East North Central", "West North Central",
                     "South Atlantic", "East South Central", "West South Central", "Mountain", "Pacific"))
TERRITORY = "Territories"
FAMILIES = frozenset(("prevention", "stable_condition", "bounded_new_concern"))


@dataclass(frozen=True)
class Resident:
    resident_id: str
    division: str
    weight: Fraction
    practical_access: bool | None


@dataclass(frozen=True)
class Household:
    household_id: str
    weight: Fraction
    # Household sampling weights and separately verified membership are retained even for zero citizens.
    eligible_members: tuple[str, ...] | None
    accessible_members: frozenset[str]
    unresolved_members: frozenset[str] = frozenset()


@dataclass(frozen=True)
class CaseAudit:
    provider: str
    family: str
    original_eligible: int
    substantive_with_timely_resolution: int
    machine_cases_reviewed: int
    independently_appropriate: int
    independently_representative: bool


@dataclass(frozen=True)
class PathwayAudit:
    region: str
    acute_route_operating: bool
    specialty_route_operating: bool
    hospital_route_operating: bool
    records_verify_receipt_responsibility_and_timeliness: bool
    outside_attendance_and_completion_reported_separately: bool
    costs_and_travel_disclosed: bool

    def passes(self):
        return (self.acute_route_operating and self.specialty_route_operating and self.hospital_route_operating
                and self.records_verify_receipt_responsibility_and_timeliness
                and self.outside_attendance_and_completion_reported_separately and self.costs_and_travel_disclosed)


def interval(weight_and_state):
    total = certain = unresolved = Fraction(0)
    for weight, valid in weight_and_state:
        if weight <= 0:
            raise ValueError("Population weights must be positive.")
        total += weight
        if valid is True:
            certain += weight
        if valid is None:
            unresolved += weight
    return (certain/total, (certain+unresolved)/total) if total else (Fraction(0), Fraction(1))


def gate(bounds, threshold, strict=False):
    lower, upper = bounds
    if (lower > threshold if strict else lower >= threshold):
        return True
    if (upper <= threshold if strict else upper < threshold):
        return False
    return None


def all_gates(states):
    states = list(states)
    if any(s is False for s in states):
        return False
    return None if any(s is None for s in states) else True


def household_access(household):
    if household.eligible_members is None:
        return None
    eligible = set(household.eligible_members)
    recorded = household.accessible_members | household.unresolved_members
    if (len(eligible) != len(household.eligible_members) or not recorded <= eligible
            or household.accessible_members & household.unresolved_members):
        raise ValueError("Reconcile roster and accessible members against the original household roster.")
    if not eligible or eligible - recorded:
        return False
    return None if household.unresolved_members else True


def rate_status(row):
    if not (0 <= row.substantive_with_timely_resolution <= row.original_eligible
            and 0 <= row.independently_appropriate <= row.machine_cases_reviewed <= row.original_eligible):
        raise ValueError("Invalid case audit counts.")
    if not row.independently_representative or min(row.original_eligible, row.machine_cases_reviewed) == 0:
        return None
    return (Fraction(row.substantive_with_timely_resolution, row.original_eligible) >= Fraction(3, 5)
            and Fraction(row.independently_appropriate, row.machine_cases_reviewed) >= Fraction(9, 10))


def evaluate(residents, households, cases, paths, *, legally_guaranteed_and_funded,
             episode_zero_charge_verified, lawful_clinical_authority_and_fallback,
             practical_access_frames_certified, approved_providers):
    people, homes, audits, routes = (list(x) for x in (residents, households, cases, paths))
    keys = [(p.provider, p.family) for p in audits]
    if (len({p.resident_id for p in people}) != len(people) or any(not p.resident_id for p in people)
            or len({p.household_id for p in homes}) != len(homes) or any(not p.household_id for p in homes)
            or any(p.division not in REGIONS | {TERRITORY} for p in people)
            or len(set(keys)) != len(keys)
            or len({p.region for p in routes}) != len(routes)):
        raise ValueError("Maintain unique original frame and reporting identities.")
    region_bounds = {r: interval((p.weight, p.practical_access) for p in people if p.division == r)
                     for r in sorted(REGIONS | {TERRITORY})}
    resident_bounds = interval((p.weight, p.practical_access) for p in people)
    home_bounds = interval((h.weight, household_access(h)) for h in homes)
    observed_regions = {p.division for p in people}
    frames = practical_access_frames_certified and bool(homes) and observed_regions == REGIONS | {TERRITORY}
    case_status = {key: rate_status(row) for key,row in zip(keys, audits)}
    need = {(p, f) for p in approved_providers for f in FAMILIES}
    clinical = all_gates(case_status.get(key) for key in need) if need else None
    path_status = {p.region: p.passes() for p in routes}
    referral = all_gates(path_status.get(r) for r in REGIONS | {TERRITORY})
    coverage = all_gates([gate(resident_bounds, Fraction(4, 5)),
                          gate(home_bounds, Fraction(1, 2), strict=True),
                          *(gate(region_bounds[r], Fraction(1, 2)) for r in REGIONS)]) if frames else None
    exact = all_gates((legally_guaranteed_and_funded, episode_zero_charge_verified,
                       lawful_clinical_authority_and_fallback, clinical, referral, coverage))
    return dict(exact=exact, practical_coverage=coverage, resident_bounds=resident_bounds,
                household_bounds=home_bounds, regional_bounds=region_bounds, clinical=clinical, outside_referrals=referral)


@dataclass(frozen=True)
class OriginalEpisode:
    original_id: str
    provider: str
    family: str
    request_on: date
    assessment_on: date | None
    timely_disposition_due: date | None
    required_followup_due: date | None
    required_followup_completed: date | None
    referred_externally: bool
    receiving_accepted_on: date | None
    receiving_receipt_and_responsibility_verified: bool
    assess_and_dispose_independently_under_authority: bool
    ordinary_closure_verified: bool
    required_patient_charge_cents: int
    ordinary_request: bool


def episode_completion(r):
    """Validate the original service timeline before aggregation into the audit."""
    if not isinstance(r.request_on, date) or not date(2035,10,1) <= r.request_on <= date(2036,9,30):
        return False
    if (not r.assess_and_dispose_independently_under_authority or r.required_patient_charge_cents != 0
            or not isinstance(r.assessment_on,date) or r.assessment_on < r.request_on
            or (r.ordinary_request and r.assessment_on > r.request_on + timedelta(days=7))):
        return False
    if r.required_followup_due is not None:
        deadline = min(r.required_followup_due, r.assessment_on+timedelta(days=30))
        if r.required_followup_completed is None or not r.assessment_on <= r.required_followup_completed <= deadline:
            return False
    if not r.referred_externally:
        return r.ordinary_closure_verified
    return (r.receiving_receipt_and_responsibility_verified and r.receiving_accepted_on is not None
            and r.timely_disposition_due is not None
            and r.assessment_on <= r.receiving_accepted_on <= r.timely_disposition_due)
