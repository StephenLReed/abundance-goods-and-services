"""Score independent grocery decision, receipt, storage and route evidence."""

from dataclasses import dataclass
from datetime import date

QUARTERS=(2,4)


def acceptable(correct,total):
    return total>0 and 9*total<=10*correct<=10*total


@dataclass(frozen=True)
class Line:
    key: str
    true_need: bool
    perishable: bool
    first_need_or_hold_correct_and_within_mandate: bool
    required_line_received_timely_usable_and_authorized: bool
    required_line_observed_in_correct_storage_timely: bool


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    family: str
    original_line_ids: frozenset[str]
    lines: tuple[Line,...]
    independent_original_scope_with_affirmed_valid_mandate: bool
    unresolved_material_safety_or_authority_incident: bool

    def __post_init__(self):
        if len(self.lines)!=len(self.original_line_ids) or {x.key for x in self.lines}!=self.original_line_ids:
            raise ValueError("Original eligible decisions, omitted lines and refusals must remain in the cohort.")

    def passed(self,storage=False):
        needed=[x for x in self.lines if x.true_need]
        no_need=[x for x in self.lines if not x.true_need]
        perishable=[x for x in needed if x.perishable]
        if (self.family not in ("broad","staple") or self.quarter not in QUARTERS
                or not self.independent_original_scope_with_affirmed_valid_mandate
                or self.unresolved_material_safety_or_authority_incident or len(self.lines)<200
                or min(len(needed),len(no_need))<60 or self.family=="broad" and len(perishable)<30):
            return False
        for rows in (self.lines,needed,no_need):
            if not acceptable(sum(x.first_need_or_hold_correct_and_within_mandate for x in rows),len(rows)):
                return False
        for rows in (needed,perishable) if self.family=="broad" else (needed,):
            if not acceptable(sum(x.required_line_received_timely_usable_and_authorized for x in rows),len(rows)):
                return False
            if storage and not acceptable(sum(x.required_line_received_timely_usable_and_authorized
                        and x.required_line_observed_in_correct_storage_timely for x in rows),len(rows)):
                return False
        return True


@dataclass(frozen=True)
class Home:
    key: str
    provider: str
    quarter: int
    family: str
    paid_distinct_us_home_and_original_need_and_payment_verified: bool
    recorded_decision_count: int
    interval_days: int
    product_groups: int
    distinct_accepted_original_auto_baskets: int
    perishable_auto_baskets: int
    independently_audited_grocery_line_totals: bool=False
    actual_accepted_all_grocery_lines: int=0
    actual_accepted_automatically_replenished_lines: int=0
    accounted_machine_placement_in_permitted_kitchen: bool=False
    original_verified_tube_baskets: int=0
    original_verified_perishable_tube_baskets: int=0

    def passed(self):
        return (self.quarter in QUARTERS and self.family in ("broad","staple")
                and self.paid_distinct_us_home_and_original_need_and_payment_verified
                and self.recorded_decision_count>=12 and self.interval_days>=30 and self.distinct_accepted_original_auto_baskets>=3
                and (self.family=="staple" or self.product_groups>=3 and 1<=self.perishable_auto_baskets<=self.distinct_accepted_original_auto_baskets))


@dataclass(frozen=True)
class Delivery:
    key: str
    day: date
    home: str
    distinct_original_auto_basket_with_valid_conditions: bool
    actual_authorized_route_and_independent_timely_take_possession: bool


@dataclass(frozen=True)
class Pilot:
    independent_operator: str
    route_kind: str
    usable_authorized_route_from_distribution_point_verified: bool
    paying_verified_independent_homes: frozenset[str]
    original_basket_ids: frozenset[str]
    deliveries: tuple[Delivery,...]

    def __post_init__(self):
        if len(self.deliveries)!=len(self.original_basket_ids) or {x.key for x in self.deliveries}!=self.original_basket_ids:
            raise ValueError("Retain one row for each originally scheduled basket, including split and failed routes.")

    def passed(self,start):
        completed=[d for d in self.deliveries if d.home in self.paying_verified_independent_homes
                   and d.distinct_original_auto_basket_with_valid_conditions
                   and d.actual_authorized_route_and_independent_timely_take_possession]
        return (self.route_kind in ("fixed_tube","wheeled") and self.usable_authorized_route_from_distribution_point_verified
                and len({d.home for d in completed})>=5 and len(self.deliveries)>=12
                and acceptable(len(completed),len(self.deliveries))
                and {(d.day-start).days//30 for d in completed}=={0,1,2})


def scope(rows):
    cohorts={}
    for row in rows:
        cohorts.setdefault(row.provider,set()).add(row.key)
    qualified=[homes for homes in cohorts.values() if len(homes)>=100]
    if len(qualified)<2:
        return False
    return len(set().union(*qualified))>=1000


def score(homes,audits,*,pilots=(),pilot_start=None,matched_consumer_confirmed=False,matched_subscription_or_manual=False):
    if len({(x.key,x.provider,x.quarter,x.family) for x in homes})!=len(homes):
        raise ValueError("Use one original row per household-provider-quarter-family.")
    if len({(a.provider,a.quarter,a.family) for a in audits})!=len(audits):
        raise ValueError("Use one original independent audit per provider-quarter-family.")
    audited={(x.provider,x.quarter,x.family):x for x in audits if x.passed()}
    records=[h for h in homes if h.passed() and (h.provider,h.quarter,h.family) in audited]

    def both_quarters(family,allowed=lambda h:True):
        return all(scope(h for h in records if h.quarter==q and h.family==family and allowed(h)) for q in QUARTERS)

    def qualified_routes(kind):
        return len({p.independent_operator for p in pilots if p.route_kind==kind and p.passed(pilot_start)})>=2

    if pilots and (pilot_start is None or pilot_start.year!=2036 or (date(2036,12,31)-pilot_start).days<89
                  or any(not 0<=(d.day-pilot_start).days<90 for p in pilots for d in p.deliveries)):
        raise ValueError("Use the same original route trial window wholly within 2036.")
    broad=both_quarters("broad")
    tube=broad and qualified_routes("fixed_tube")
    confirmed=not broad and matched_consumer_confirmed
    return dict(broad=broad,staple_or_broad=broad or both_quarters("staple"),
                majority=broad and both_quarters("broad",lambda h:h.independently_audited_grocery_line_totals
                    and h.actual_accepted_all_grocery_lines<2*h.actual_accepted_automatically_replenished_lines<=2*h.actual_accepted_all_grocery_lines),
                storage=broad and both_quarters("broad",lambda h:h.accounted_machine_placement_in_permitted_kitchen
                    and audited[h.provider,h.quarter,h.family].passed(storage=True)),
                wheeled=broad and qualified_routes("wheeled"),tube=tube,
                tube_scale=tube and both_quarters("broad",lambda h:3<=h.original_verified_tube_baskets<=h.distinct_accepted_original_auto_baskets
                         and 1<=h.original_verified_perishable_tube_baskets<=min(h.original_verified_tube_baskets,h.perishable_auto_baskets)),
                ordered_confirmed=confirmed,ordered_manual=not broad and not confirmed and matched_subscription_or_manual)
