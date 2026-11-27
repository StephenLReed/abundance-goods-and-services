"""Initial independent deployment and participation contract."""

from collections import Counter
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Session:
    first_guest_opportunity_in_visit_id: str
    audited_guest_id: str
    offering: str
    occupied_home: str
    activity: str
    ordinary_invited_in_fixed_quarter: bool
    accessible_persistent_account_and_install_not_required: bool
    completed_consequential_action_minutes: float | None
    opted_to_act: bool


def use_qualifies(sessions, offerings, activities):
    if len(offerings) < 2 or len(activities) < 2:
        return False
    retained = [s for s in sessions if s.ordinary_invited_in_fixed_quarter
                and s.offering in offerings and s.activity in activities]
    if len(retained) < 100 or len({s.first_guest_opportunity_in_visit_id for s in retained}) != len(retained):
        return False
    if len({s.occupied_home for s in retained}) < 20:
        return False
    by_pair = Counter((s.offering, s.activity) for s in retained)
    if any(sum(s.activity == a for s in retained) < 25 for a in activities):
        return False
    for o in offerings:
        home_set = {s.occupied_home for s in retained if s.offering == o}
        if (len(home_set) < 10 or sum(s.offering == o for s in retained) < 35
                or any(by_pair[o, a] < 15 for a in activities)):
            return False
    if any(not s.accessible_persistent_account_and_install_not_required for s in retained):
        return False
    volunteers = [s for s in retained if s.opted_to_act]
    success = sum(s.completed_consequential_action_minutes is not None
                  and 0 <= s.completed_consequential_action_minutes <= 5 for s in volunteers)
    return bool(volunteers) and success >= .85 * len(volunteers)


@dataclass(frozen=True)
class Trial:
    participants_in_original_frame: int
    all_original_invitations_and_verbal_actions_retained: bool
    matched_randomized_with_independent_cluster_adjustment: bool
    difference: float
    lower_95_bound: float

    def qualifies(self):
        return (self.participants_in_original_frame >= 240
                and self.all_original_invitations_and_verbal_actions_retained
                and self.matched_randomized_with_independent_cluster_adjustment
                and isfinite(self.difference) and isfinite(self.lower_95_bound)
                and .10 <= self.difference <= 1 and 0 < self.lower_95_bound <= self.difference)


@dataclass(frozen=True)
class PrivacyAudit:
    offering: str
    independent_synthetic_households_tested: bool
    membership_billing_and_controls_scoped: bool
    both_directions_history_and_inference_examined: bool
    linked_apps_shared_screens_and_transitions_examined: bool
    expiry_revocation_and_no_persistent_link_verified: bool
    no_unresolved_relevant_exposure: bool
    included_in_normal_visit_price: bool

    def qualifies(self):
        return (self.independent_synthetic_households_tested and self.membership_billing_and_controls_scoped
                and self.both_directions_history_and_inference_examined
                and self.linked_apps_shared_screens_and_transitions_examined
                and self.expiry_revocation_and_no_persistent_link_verified
                and self.no_unresolved_relevant_exposure)


def qualifies(sessions, offerings, activities, audits, trial, *, included=False):
    return (len(audits) == len(offerings) and {a.offering for a in audits} == offerings
            and all(a.qualifies() and (not included or a.included_in_normal_visit_price) for a in audits)
            and use_qualifies(sessions, offerings, activities) and trial.qualifies())
