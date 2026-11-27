"""Score separately audited household service, release and actual exposure evidence."""

from dataclasses import dataclass

FAMILIES=("meal","medicine","supplement")
QUARTERS=(2,4)


@dataclass(frozen=True)
class Household:
    home: str
    provider: str
    quarter: int
    family: str
    original_opportunities: int
    covered_days: int
    independently_paid_eligible_us_household: bool
    verified_in_scope_input_changes_at_least_one_workflow: bool
    timely_first_meals_with_verified_result: int=0
    timed_breakfast_and_machine_clearing_audited: bool=False
    independently_supported_protein_and_two_named_nutrients: bool=False
    clinically_appropriate_systemic_exposure_from_same_validated_platform: str | None=None

    def passed(self):
        if (self.family not in FAMILIES or self.quarter not in QUARTERS or not self.independently_paid_eligible_us_household
                or self.original_opportunities<20 or self.covered_days<30
                or not self.verified_in_scope_input_changes_at_least_one_workflow):
            return False
        return (self.family!="meal" or 9*self.original_opportunities<=10*self.timely_first_meals_with_verified_result
                <=10*self.original_opportunities)


@dataclass(frozen=True)
class Order:
    order: str
    home: str
    planned_release: bool
    independently_correct_original_first_outcome: bool
    unresolved_material_release_error: bool


@dataclass(frozen=True)
class ReleaseAudit:
    provider: str
    quarter: int
    family: str
    original_order_ids: frozenset[str]
    orders: tuple[Order,...]
    independent_trace_scope_authority_and_actual_article_verified: bool

    def __post_init__(self):
        if len(self.orders)!=len(self.original_order_ids) or {o.order for o in self.orders}!=self.original_order_ids:
            raise ValueError("Preserve all original order rows and outcome classes.")

    def passed(self):
        relevant=[o for o in self.orders if o.planned_release]
        correct=sum(o.independently_correct_original_first_outcome for o in self.orders)
        correct_release=sum(o.independently_correct_original_first_outcome for o in relevant)
        threshold={"medicine":99,"supplement":95}.get(self.family)
        return (threshold is not None and self.quarter in QUARTERS and self.independent_trace_scope_authority_and_actual_article_verified
                and len(self.orders)>=200 and len(relevant)>=160 and not any(o.unresolved_material_release_error for o in self.orders)
                and 100*correct>=threshold*len(self.orders) and 100*correct_release>=threshold*len(relevant))


def qualifying(rows):
    by={}
    for row in rows:
        by.setdefault(row.provider,set()).add(row.home)
    permitted={p for p in by if len(by[p])>=100}
    if len(permitted)<2:
        return set()
    selected=set().union(*(by[p] for p in permitted))
    return selected if len(selected)>=1000 else set()


def score(rows,audits,*,independent_e091_qualified_platform=None):
    household_keys={(r.home,r.provider,r.family,r.quarter) for r in rows}
    audit_keys={(a.provider,a.family,a.quarter) for a in audits}
    if len(household_keys)!=len(rows) or len(audit_keys)!=len(audits):
        raise ValueError("Supply one original record per household-provider-family-quarter and one audit per provider-family-quarter.")
    approved={(a.provider,a.family,a.quarter) for a in audits if a.passed()}
    groups={(f,q):[r for r in rows if r.family==f and r.quarter==q and r.passed()
                    and (f=="meal" or (r.provider,f,q) in approved)] for f in FAMILIES for q in QUARTERS}

    def scope(f,q,eligible=lambda r:True):
        return qualifying(r for r in groups[f,q] if eligible(r))

    def shared_scope(q,eligible=lambda r:True):
        homes=set.intersection(*(scope(f,q,eligible) for f in FAMILIES))
        while len(homes)>=1000:
            retained=set.intersection(*(scope(f,q,lambda r:eligible(r) and r.home in homes) for f in FAMILIES))
            if retained==homes:
                return homes
            homes=retained
        return set()

    both={f:all(scope(f,q) for q in QUARTERS) for f in FAMILIES}
    same=all(shared_scope(q) for q in QUARTERS)
    literal=same and bool(independent_e091_qualified_platform) and all(shared_scope(
        q,lambda r:r.family=="meal" or
        r.clinically_appropriate_systemic_exposure_from_same_validated_platform==independent_e091_qualified_platform) for q in QUARTERS)
    return dict(**both,all_families=all(both.values()),same_homes=same,literal=literal,
                breakfast=all(scope("meal",q,lambda r:r.timed_breakfast_and_machine_clearing_audited) for q in QUARTERS),
                nutrients=all(scope("meal",q,lambda r:r.independently_supported_protein_and_two_named_nutrients) for q in QUARTERS))
