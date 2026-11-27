"""Score original complete loads, with independently audited component scopes."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction


@dataclass(frozen=True)
class Item:
    key: str
    original_care_class: str
    actual_sorted_class: str | None
    intended_storage: str
    actual_storage: str | None
    predeclared_excluded: bool
    withheld_and_returned_correctly: bool
    washed_to_soil_moisture_and_damage_limits: bool
    independently_accepted_fold_or_hang: bool

    def stored(self):
        return bool(self.intended_storage) and self.actual_storage==self.intended_storage


@dataclass(frozen=True)
class Load:
    key: str
    day: date
    original_items: frozenset[str]
    items: tuple[Item,...]
    wash_dry_scope_verified: bool
    fold_scope_verified: bool
    workplace_clear_and_safety_verified: bool
    accepted_first_complete_assignment: bool
    first_elapsed_hours: Fraction | None
    total_active_person_minutes_including_periodic: Fraction
    powered_stages_operated_or_guided_by_person: bool
    began_at_original_unsorted_intake: bool
    strong_mix_prespecified: bool=False
    prospectively_eligible_stain: bool=False
    stain_first_treatment_before_agreed_deadline: bool=False
    fabric_undamaged_after_treatment: bool=False
    independent_blinded_residual_stain_reduction: Fraction | None=None

    def __post_init__(self):
        if len(self.items)!=len(self.original_items) or {i.key for i in self.items}!=self.original_items:
            raise ValueError("Keep all originally supplied items, including scoped and rejected garments.")

    def scoped_items(self):
        return [i for i in self.items if not i.predeclared_excluded]

    def wash_dry(self):
        active=self.scoped_items()
        return bool(self.wash_dry_scope_verified and active and all(i.washed_to_soil_moisture_and_damage_limits for i in active))

    def fold(self):
        active=self.scoped_items()
        return bool(self.fold_scope_verified and active and all(i.independently_accepted_fold_or_hang for i in active))

    def complete(self):
        return (self.wash_dry() and self.fold() and self.workplace_clear_and_safety_verified
                and self.accepted_first_complete_assignment and self.began_at_original_unsorted_intake
                and self.first_elapsed_hours is not None and 0<=self.first_elapsed_hours<=8
                and 0<=self.total_active_person_minutes_including_periodic<=10 and not self.powered_stages_operated_or_guided_by_person
                and all(i.withheld_and_returned_correctly if i.predeclared_excluded else (
                    bool(i.original_care_class) and i.actual_sorted_class==i.original_care_class and i.stored()) for i in self.items))

    def stain(self):
        r=self.independent_blinded_residual_stain_reduction
        return (self.complete() and self.prospectively_eligible_stain and self.stain_first_treatment_before_agreed_deadline
                and self.fabric_undamaged_after_treatment and r is not None and Fraction(1,5)<=r<=1)


@dataclass(frozen=True)
class Mending:
    key: str
    day: date
    original_eligible_seam_hem_or_closure: bool
    independently_accepted_first_function_and_retention: bool


@dataclass(frozen=True)
class Home:
    key: str
    offering: str
    verified_independent_paid_us_home: bool
    original_load_ids: frozenset[str]
    original_mending_ids: frozenset[str]
    loads: tuple[Load,...]
    mending: tuple[Mending,...]=()

    def frame(self,start):
        for records,original in ((self.loads,self.original_load_ids),(self.mending,self.original_mending_ids)):
            if len(records)!=len(original) or {r.key for r in records}!=original:
                raise ValueError("Keep all original loads and repairs in their original scope.")
            if any(not 0<=(r.day-start).days<90 for r in records):
                raise ValueError("Every original attempt belongs to the frozen ninety-day window.")


def floor(rows,predicate,start,minimum,block=1,require_block_pass=False):
    if len(rows)<minimum or 10*sum(predicate(r) for r in rows)<9*len(rows):
        return False
    for i in range(3):
        positions=[x for x in rows if (x.day-start).days//30==i]
        if len(positions)<block or (require_block_pass and not any(predicate(x) for x in positions)):
            return False
    return True


def assess(homes, *, original_home_ids, independent_paid_offerings, original_start):
    homes=list(homes)
    if ({h.key for h in homes}!=original_home_ids or len(homes)!=len(original_home_ids)
            or any(h.offering not in independent_paid_offerings for h in homes)
            or original_start.year!=2036 or (date(2036,12,31)-original_start).days<89):
        raise ValueError("Use the independently frozen original homes, offerings and calendar.")
    for h in homes:
        h.frame(original_start)
    paid=[h for h in homes if h.verified_independent_paid_us_home]

    def support(rows):
        return len(rows)>=5 and len({h.offering for h in rows})>=2

    def home_pass(h,fn):
        return floor(h.loads,fn,original_start,20,require_block_pass=True)

    def exact(h):
        care={i.actual_sorted_class for load in h.loads if load.complete() for i in load.scoped_items()}
        return len(care)>=2 and home_pass(h,Load.complete)

    core=[h for h in paid if exact(h)]
    mix=[h for h in core if floor([r for r in h.loads if r.strong_mix_prespecified],
                                  Load.complete,original_start,6,block=2)]
    stain=[h for h in core if floor([r for r in h.loads if r.prospectively_eligible_stain],
                                    Load.stain,original_start,3)]
    mended=[h for h in core if floor([r for r in h.mending if r.original_eligible_seam_hem_or_closure],
               lambda r:r.independently_accepted_first_function_and_retention,original_start,3)]
    joint={h.key for h in mix}&{h.key for h in stain}&{h.key for h in mended}
    return dict(wash_dry=support([h for h in paid if home_pass(h,Load.wash_dry)]),
                fold=support([h for h in paid if home_pass(h,Load.fold)]),
                complete=support(core),mixed=support(mix),stain=support(stain),minor_mending=support(mended),
                overlap=support([h for h in core if h.key in joint]))
