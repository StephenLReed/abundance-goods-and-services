"""Assess original dated paid home fitting, making and repair orders."""

from dataclasses import dataclass
from datetime import date

FAMILIES=("fit","clothing_make","shoe_make","clothing_repair","shoe_repair")
FIT_CLASSES=("clothing","shoe")
FABRICATION=("clothing_make","shoe_make")
REPAIRS=("clothing_repair","shoe_repair")


@dataclass(frozen=True)
class Order:
    key: str
    admitted_day: date
    observed_handoff_day: date | None
    actual_elapsed_hours: float
    verified_paid_original_timely_accepted_handoff: bool
    machine_performed_credited_defining_work_in_home: bool
    retained_under_preregistered_wear_or_wash_followup: bool
    overnight_materials_already_on_hand: bool=False
    fit_class: str | None=None
    independent_fit_reference_used_on_actual_item_and_accepted: bool=False

    def passing(self,family,overnight):
        if not (self.verified_paid_original_timely_accepted_handoff
                and self.machine_performed_credited_defining_work_in_home
                and self.observed_handoff_day is not None and self.observed_handoff_day>=self.admitted_day
                and 0<=self.actual_elapsed_hours<=336):
            return False
        if overnight and (self.actual_elapsed_hours>12 or not self.overnight_materials_already_on_hand):
            return False
        if family=="fit":
            return self.fit_class in FIT_CLASSES and self.independent_fit_reference_used_on_actual_item_and_accepted
        return self.retained_under_preregistered_wear_or_wash_followup


@dataclass(frozen=True)
class Site:
    home: str
    family: str
    shared_start: date
    original_job_ids: frozenset[str]
    original_orders: tuple[Order,...]
    independently_operated_occupied_us_home_and_authorized_scope: bool
    matched_registered_original_work_and_followup_verified: bool

    def __post_init__(self):
        if len(self.original_orders)!=len(self.original_job_ids) or {o.key for o in self.original_orders}!=self.original_job_ids:
            raise ValueError("Retain original admitted paid orders, failures and rework.")
        if (self.shared_start.year!=2036 or (date(2036,12,31)-self.shared_start).days<89
                or any(not 0<=(o.admitted_day-self.shared_start).days<90 for o in self.original_orders)):
            raise ValueError("Use an original 90-day window wholly within 2036.")

    def passing(self,overnight=False):
        f=self.family
        original=self.original_orders
        if (f not in FAMILIES or overnight and f not in FABRICATION or len(original)<20
                or not self.independently_operated_occupied_us_home_and_authorized_scope
                or not self.matched_registered_original_work_and_followup_verified):
            return False
        passed=[o for o in original if o.passing(f,overnight)]
        observed_blocks={(o.observed_handoff_day-self.shared_start).days//30 for o in passed}
        if 20*len(passed)<17*len(original) or not {0,1,2}<=observed_blocks:
            return False
        if f=="fit":
            for kind in FIT_CLASSES:
                class_assigned=sum(o.fit_class==kind for o in original)
                class_passed=sum(o.fit_class==kind for o in passed)
                if class_assigned<10 or 20*class_passed<17*class_assigned:
                    return False
        return True


def score(records,*,independently_matched_offsite_workshop=False,independently_matched_guided_home_kits=False):
    if len({(s.home,s.family,s.shared_start) for s in records})!=len(records):
        raise ValueError("Use an original household-family-window only once.")

    def qualified_scope(f,overnight=False):
        by_window={}
        for site in records:
            if site.family==f and site.passing(overnight):
                by_window.setdefault(site.shared_start,set()).add(site.home)
        return {start:homes for start,homes in by_window.items() if len(homes)>=2}

    qualified={f:qualified_scope(f) for f in FAMILIES}
    earned={f:bool(qualified[f]) for f in FAMILIES}
    all_five=all(earned.values())
    windows=set.intersection(*(set(scope) for scope in qualified.values()))
    shared=any(len(set.intersection(*(scope[start] for scope in qualified.values())))>=2 for start in windows)
    clothes_overnight=bool(qualified_scope("clothing_make",True))
    shoes_overnight=bool(qualified_scope("shoe_make",True))
    catalog=all(earned[f] for f in ("fit","clothing_make","clothing_repair","shoe_repair"))
    workshop=not all_five and independently_matched_offsite_workshop
    return dict(**earned,clothing_bundle=all(earned[f] for f in ("fit","clothing_make","clothing_repair")),
                shoe_bundle=all(earned[f] for f in ("fit","shoe_make","shoe_repair")),
                catalog=catalog,catalog_overnight=catalog and clothes_overnight,all_five=all_five,
                shared_homes=shared,clothes_overnight=clothes_overnight,shoes_overnight=shoes_overnight,
                all_five_and_overnight=all_five and clothes_overnight and shoes_overnight,
                ordered_workshop=workshop,ordered_kit=not all_five and not workshop and independently_matched_guided_home_kits)
