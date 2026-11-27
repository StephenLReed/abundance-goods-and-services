"""Resolve original household fabrication and complete bulk-custody observations."""

from collections import Counter
from dataclasses import dataclass

QUARTERS=(2,4)
CATEGORIES=("part","play_model","fastener")


def meets(passed,total):
    return 0<total and 9*total<=10*passed<=10*total


@dataclass(frozen=True)
class Article:
    key: str
    home: str
    category: str
    declared_uncommon_original: bool
    actual_hours_since_original_request: float
    total_human_active_minutes: float
    primary_useful_geometry_made_in_verified_eligible_home: bool
    ready_and_independently_accepted_with_fit_strength_and_safe_scope: bool
    input_and_physical_process: str

    def passed(self):
        return (0<=self.actual_hours_since_original_request<=12 and 0<=self.total_human_active_minutes<=10
                and self.primary_useful_geometry_made_in_verified_eligible_home
                and self.ready_and_independently_accepted_with_fit_strength_and_safe_scope)


@dataclass(frozen=True)
class FabricationAudit:
    provider: str
    quarter: int
    original_ids: frozenset[str]
    articles: tuple[Article,...]
    independently_verified_original_admission_scope_and_safe_niche: bool
    physically_distinct_input_and_process_validated: frozenset[str]=frozenset()

    def __post_init__(self):
        if len(self.articles)!=len(self.original_ids) or {a.key for a in self.articles}!=self.original_ids:
            raise ValueError("Keep every original eligible request, including refusal and missing result.")

    def passed(self):
        jobs=self.articles
        if (self.quarter not in QUARTERS or not self.independently_verified_original_admission_scope_and_safe_niche
                or len(jobs)<200 or any(a.category not in CATEGORIES for a in jobs)
                or any(n>5 for n in Counter((a.home,a.category) for a in jobs).values())
                or not meets(sum(a.passed() for a in jobs),len(jobs))):
            return False
        groups=[([a for a in jobs if a.category==c],50) for c in CATEGORIES]
        groups.append(([a for a in jobs if a.declared_uncommon_original],25))
        return all(len(group)>=minimum and meets(sum(a.passed() for a in group),len(group)) for group,minimum in groups)

    def two_processes(self):
        paths=self.physically_distinct_input_and_process_validated
        if not self.passed() or len(paths)<2:
            return False
        for p in paths:
            jobs=[a for a in self.articles if a.input_and_physical_process==p]
            if len(jobs)<100 or not meets(sum(a.passed() for a in jobs),len(jobs)):
                return False
        return True


@dataclass(frozen=True)
class Home:
    key: str
    provider: str
    quarter: int
    independent_paid_occupied_and_configured_us_home: bool
    confirmed_successful_original_articles: int
    distinct_functional_families: int
    includes_accepted_uncommon_geometry_original: bool
    eight_week_article_span: bool
    completed_two_eligible_items_each_independent_process: bool=False
    original_complete_bulk_orders: int=0
    distinct_bulk_supply_categories: int=0
    eight_week_bulk_span: bool=False
    legitimate_independent_tube_operator: str | None=None
    original_complete_bulk_tube_orders: int=0

    def passed(self):
        return (self.quarter in QUARTERS and self.independent_paid_occupied_and_configured_us_home
                and self.confirmed_successful_original_articles>=4 and self.distinct_functional_families>=2
                and self.includes_accepted_uncommon_geometry_original and self.eight_week_article_span)

    def bulk(self):
        return self.original_complete_bulk_orders>=3 and self.distinct_bulk_supply_categories>=2 and self.eight_week_bulk_span

    def tube(self):
        return (self.bulk() and bool(self.legitimate_independent_tube_operator)
                and 3<=self.original_complete_bulk_tube_orders<=self.original_complete_bulk_orders)


@dataclass(frozen=True)
class Bulk:
    key: str
    enrolled_residential_home: str
    independently_measured_product_mass_kg: float
    independently_measured_unpacked_product_volume_l: float
    independently_verified_complete_correct_timely_household_receipt_in_condition: bool
    entire_original_order_observed_through_permitted_physical_tube: bool

    def passed(self,tube):
        return ((self.independently_measured_product_mass_kg>=5 or self.independently_measured_unpacked_product_volume_l>=15)
                and self.independently_verified_complete_correct_timely_household_receipt_in_condition
                and (not tube or self.entire_original_order_observed_through_permitted_physical_tube))


@dataclass(frozen=True)
class BulkAudit:
    operator: str
    quarter: int
    original_ids: frozenset[str]
    episodes: tuple[Bulk,...]
    independent_scope_conditions_and_verified_paid_service: bool
    residential_network_site: str | None=None
    audited_original_orders_are_all_tube_assigned: bool=False

    def __post_init__(self):
        if len(self.episodes)!=len(self.original_ids) or {b.key for b in self.episodes}!=self.original_ids:
            raise ValueError("Retain each original whole order once, including split routes.")

    def passed(self,minimum,tube=False):
        return (self.quarter in QUARTERS and self.independent_scope_conditions_and_verified_paid_service
                and (not tube or self.audited_original_orders_are_all_tube_assigned)
                and len(self.episodes)>=minimum
                and meets(sum(b.passed(tube) for b in self.episodes),len(self.episodes)))


def scope(rows):
    groups={}
    for h in rows:
        groups.setdefault(h.provider,set()).add(h.key)
    candidates=[part for part in groups.values() if len(part)>=100]
    return len(set().union(*candidates)) if len(candidates)>=2 else 0


def score(homes,fabrication,bulk_audits,networks=(),*,tube_by_provider=(),independent_occupied_us_homes=None,
          independently_matched_surface=False,independently_matched_stock=False,independently_matched_central=False):
    for audits in (fabrication,bulk_audits,networks,tube_by_provider):
        keys={(a.provider if isinstance(a,FabricationAudit) else a.operator,a.quarter) for a in audits}
        if len(keys)!=len(audits):
            raise ValueError("Score one original audit per provider or network in each quarter.")
    valid={(a.provider,a.quarter):a for a in fabrication if a.passed()}
    delivery={(a.operator,a.quarter) for a in bulk_audits if a.passed(200)}
    eligible={q:[h for h in homes if h.quarter==q and h.passed() and (h.provider,q) in valid] for q in QUARTERS}
    bulk={q:[h for h in eligible[q] if h.bulk() and (h.provider,q) in delivery] for q in QUARTERS}
    verified={q:scope(eligible[q]) for q in QUARTERS}
    core=min(verified.values())>=1000
    joint=core and all(scope(bulk[q])>=1000 for q in QUARTERS)
    operators={q:set() for q in QUARTERS}
    full={q:set() for q in QUARTERS}
    for a in networks:
        if a.quarter not in QUARTERS or a.residential_network_site is None or not a.passed(20,True):
            continue
        received={b.enrolled_residential_home for b in a.episodes if b.passed(True)}
        homes_at_network={h.key for h in bulk[a.quarter] if h.tube() and h.legitimate_independent_tube_operator==a.operator}
        if len(homes_at_network & received)>=5:
            operators[a.quarter].add((a.operator,a.residential_network_site))
            if a.passed(200,True):
                full[a.quarter].add(a.operator)
    paired=set.intersection(*operators.values())
    pilot=joint and len({o for o,s in paired})>=2 and len({s for o,s in paired})>=2
    provider_tube={(a.operator,a.quarter) for a in tube_by_provider if a.passed(200,True)}
    tube=pilot and all(scope(h for h in bulk[q] if h.tube() and h.legitimate_independent_tube_operator in full[q]
                         and (h.provider,q) in provider_tube)>=1000 for q in QUARTERS)
    two=core and all(scope(h for h in eligible[q] if h.completed_two_eligible_items_each_independent_process
                         and valid[h.provider,q].two_processes())>=1000 for q in QUARTERS)
    surface=not tube and independently_matched_surface
    stock=not tube and not surface and independently_matched_stock
    return dict(core=core,bulk=joint,pilot=pilot,tube=tube,two_processes=two,
                one_percent=core and bool(independent_occupied_us_homes and independent_occupied_us_homes>0
                   and all(independent_occupied_us_homes<=100*v and v<=independent_occupied_us_homes for v in verified.values())),
                ordered_surface=surface,ordered_stock=stock,
                ordered_central=not tube and not surface and not stock and independently_matched_central)
