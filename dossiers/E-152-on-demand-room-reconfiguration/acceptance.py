"""Score safe, first-request layouts on the original occupied-home workload."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction

MODES={"work","exercise","nursery"}
ACCEPTABLE_TWO=MODES|{"daily_living_sleep"}


@dataclass(frozen=True)
class Change:
    key: str
    day: date
    from_layout: str
    target: str
    authorized_different_original_mode_and_site_limits: bool
    elapsed_original_minutes: Fraction | None
    independently_usable_with_previous_equipment_clear: bool
    actual_powered_physical_reconfiguration: bool
    routine_human_furniture_handling_after_request: bool
    stabilized_egress_and_safety_interlocks_worked: bool
    approved_adult_stationary_during_movement: bool
    no_advance_household_clearing_or_staging: bool
    supervised_nursery_only_after_approved_motion_complete: bool
    unresolved_severe_hazard: bool

    def passes(self,powered=True, variant="ordinary"):
        return (self.authorized_different_original_mode_and_site_limits and self.from_layout!=self.target
                and self.elapsed_original_minutes is not None and 0<=self.elapsed_original_minutes<=10
                and self.independently_usable_with_previous_equipment_clear and self.stabilized_egress_and_safety_interlocks_worked
                and not self.unresolved_severe_hazard and (
                    self.target!="nursery" or self.supervised_nursery_only_after_approved_motion_complete)
                and (not powered or (self.actual_powered_physical_reconfiguration and not self.routine_human_furniture_handling_after_request))
                and (variant!="occupied" or self.approved_adult_stationary_during_movement)
                and (variant!="unstaged" or self.no_advance_household_clearing_or_staging))


@dataclass(frozen=True)
class Home:
    key: str
    independently_operated_occupied_paid_us_home: bool
    original_start: date
    original_requests: frozenset[str]
    changes: tuple[Change,...]
    independent_commissioning_and_continuous_egress_verified: bool
    ordinary_furnishings_and_no_custom_mounting_or_storage: bool=False
    independently_validated_one_common_real_room: bool=True

    def __post_init__(self):
        if len(self.changes)!=len(self.original_requests) or {r.key for r in self.changes}!=self.original_requests:
            raise ValueError("Retain all original attempted eligible changes including blocked and late results.")
        if (self.original_start.year!=2036 or (date(2036,12,31)-self.original_start).days<89
                or any(not 0<=(r.day-self.original_start).days<90 for r in self.changes)):
            raise ValueError("Use the original common 2036 room window.")

    def passes(self, modes=MODES, *, powered=True, variant="ordinary"):
        eligible=[x for x in self.changes if x.target in modes]
        accepted=[x for x in eligible if x.passes(powered,variant)]
        return (self.independently_operated_occupied_paid_us_home and self.independent_commissioning_and_continuous_egress_verified
                and (variant=="separate" or self.independently_validated_one_common_real_room)
                and not any(x.unresolved_severe_hazard for x in self.changes)
                and len(eligible)>=45 and 20*len(accepted)>=17*len(eligible)
                and all(sum(r.target==m for r in eligible)>=10 and sum(r.target==m for r in accepted)>=4 for m in modes)
                and {(x.day-self.original_start).days//30 for x in accepted}=={0,1,2})


@dataclass(frozen=True)
class Cohort:
    original_homes: frozenset[str]
    homes: tuple[Home,...]
    independent_scope_and_original_layout_matches: bool

    def __post_init__(self):
        if len(self.homes)!=len(self.original_homes) or {h.key for h in self.homes}!=self.original_homes:
            raise ValueError("Retain all original home identities and matched sites.")

    def two(self, mode, *, powered=True, variant="ordinary"):
        return self.independent_scope_and_original_layout_matches and sum(
            h.passes(mode,powered=powered,variant=variant) for h in self.homes)>=2


def score(main, *, no_staging=None, occupied_adult=None, mobile=None, manual=None, separate=None):
    three=main.two(MODES)
    two=any(main.two({"work",m}) for m in ACCEPTABLE_TWO-{"work"})
    fixed_manual=not three and manual is not None and manual.two(MODES,powered=False)
    different=not three and not fixed_manual and separate is not None and separate.two(MODES,powered=False,variant="separate")
    return dict(three=three,two=three or two,
                no_staging=three and no_staging is not None and no_staging.two(MODES,variant="unstaged"),
                adult_occupied=three and occupied_adult is not None and occupied_adult.two(MODES,variant="occupied"),
                mobile_ordinary=three and mobile is not None and mobile.independent_scope_and_original_layout_matches
                    and any(h.ordinary_furnishings_and_no_custom_mounting_or_storage and h.passes(MODES)
                            for h in mobile.homes),
                ordered_manual=fixed_manual,ordered_separate=different)
