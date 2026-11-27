"""Linked household access, probe and retained learning gates."""

from dataclasses import dataclass

DIVISIONS = ("NE", "MA", "ENC", "WNC", "SA", "ESC", "WSC", "MT", "PAC")
STRATA = frozenset((*DIVISIONS, "territories"))
CATEGORIES = frozenset(("gear", "media", "tutoring"))


@dataclass(frozen=True)
class Region:
    geography: str
    original_household_weight: int
    verified_joint_reach_lower: float


@dataclass(frozen=True)
class Probe:
    stratum: str
    category: str
    original_requests: int
    timely_fulfilled_and_suitable: int
    independent_inclusion_and_stratum_audit: bool

    def qualifies(self):
        return (self.independent_inclusion_and_stratum_audit and self.original_requests >= 100
                and .9 * self.original_requests <= self.timely_fulfilled_and_suitable <= self.original_requests)


def qualifies(regions, probes, national_joint_lower, *, universal=False, funded_universal=False,
              linked_original_household_panel_and_no_mandatory_charges=False):
    if not linked_original_household_panel_and_no_mandatory_charges:
        return False
    if len(regions) != len(STRATA) or {r.geography for r in regions} != STRATA:
        return False
    if any(not (r.original_household_weight > 0 and 0 <= r.verified_joint_reach_lower <= 1) for r in regions):
        return False
    if any(r.geography in DIVISIONS and r.verified_joint_reach_lower < .20 for r in regions):
        return False
    groups = {p.stratum for p in probes}
    if len(groups) < 2 or len(probes) != len(groups) * len(CATEGORIES):
        return False
    if {(p.stratum, p.category) for p in probes} != {(s, c) for s in groups for c in CATEGORIES}:
        return False
    if not all(p.qualifies() for p in probes) or not .5 <= national_joint_lower <= 1:
        return False
    return not universal or funded_universal and national_joint_lower >= .8


@dataclass(frozen=True)
class Retention:
    in_two_subjects_matched_exposure_and_blinded_unaided: bool
    human_effect: float
    human_lower: float
    machine_minus_human_lower: float

    def qualifies(self, machine=True):
        return (self.in_two_subjects_matched_exposure_and_blinded_unaided
                and self.human_effect >= .15 and 0 < self.human_lower <= self.human_effect
                and (not machine or self.machine_minus_human_lower > -.10))
