"""Score travel options on original itinerary, baggage and textile identities."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction

QUARTERS={2,4}


@dataclass(frozen=True)
class Item:
    identity: str
    group: str
    eligible_original_bag_line: bool
    essential_original_bag_line: bool
    correctly_packed: bool
    correctly_in_approved_room_position: bool
    original_return_textile: bool
    essential_return_textile: bool
    washed_dried_and_stored_at_home: bool


@dataclass(frozen=True)
class Trip:
    identity: str
    buyer: str
    household: str
    route: str
    origin_region: str
    destination_region: str
    bought: datetime
    nights: int
    original_bag: str
    trace_of_first_and_any_replacement_bag_independently_verified: bool
    paid_completed_itinerary: bool
    approved_committed_lodging_and_separate_transport_or_service: bool
    paid_and_authority_changes_refunds_and_constraints_verified: bool
    original_item_ids: frozenset[str]
    observed_items: tuple[Item,...]
    no_forbidden_substituted_or_unauthorized_items: bool
    pack_completed: datetime | None
    sealed_dispatch: datetime | None
    property_custody: datetime | None
    property_custody_deadline: datetime
    original_scheduled_arrival: datetime
    actual_arrival: datetime | None
    accepted_by_named_authorized_recipient: bool
    qualified_machine_packing: bool
    original_no_human_staging: bool
    active_packing_minutes: Fraction
    room_placement_completed: datetime | None
    authorized_room_and_machine_placement_continued_secure: bool
    active_room_support_minutes: Fraction
    first_authorized_home_directed_return_receipt: datetime | None
    original_home_return: datetime
    actual_home_return: datetime | None
    laundry_actually_returned_to_home_storage: datetime | None
    original_return_laundry_and_machine_home_placement_verified: bool
    machine_repack_custody_and_home_transfer_verified: bool
    legal_cross_border_original_corridor_verified: bool=False

    def __post_init__(self):
        if len(self.observed_items)!=len(self.original_item_ids) or {i.identity for i in self.observed_items}!=self.original_item_ids:
            raise ValueError("Retain correct, lost, rejected and replaced outcomes on original item identities.")
        if any((i.essential_original_bag_line and not i.eligible_original_bag_line)
               or (i.essential_return_textile and not i.original_return_textile) for i in self.observed_items):
            raise ValueError("An essential line must belong to its original permitted scope.")

    def booking(self):
        return (self.nights>=3 and self.paid_completed_itinerary and self.approved_committed_lodging_and_separate_transport_or_service
                and self.paid_and_authority_changes_refunds_and_constraints_verified)

    def custody(self):
        return (self.binding_bag() and self.sealed_dispatch is not None and self.property_custody is not None
                and self.bought<=self.sealed_dispatch<=self.property_custody<=self.property_custody_deadline
                <=self.original_scheduled_arrival-timedelta(hours=1) and self.accepted_by_named_authorized_recipient)

    def binding_bag(self):
        return bool(self.original_bag) and self.trace_of_first_and_any_replacement_bag_independently_verified

    def packing(self):
        items=[i for i in self.observed_items if i.eligible_original_bag_line]
        ordinary=[i for i in items if not i.essential_original_bag_line]
        return (self.binding_bag() and len(items)>=12 and len({i.group for i in items if i.group})>=4
                and all(i.correctly_packed for i in items if i.essential_original_bag_line)
                and 20*sum(i.correctly_packed for i in ordinary)>=19*len(ordinary)
                and self.no_forbidden_substituted_or_unauthorized_items and self.qualified_machine_packing
                and self.pack_completed is not None and self.sealed_dispatch is not None
                and self.bought<=self.pack_completed<=self.sealed_dispatch and 0<=self.active_packing_minutes<=10)

    def room(self):
        items=[i for i in self.observed_items if i.eligible_original_bag_line]
        return (len(items)>=12 and self.room_placement_completed is not None and self.actual_arrival is not None
                and self.property_custody is not None
                and self.property_custody<=self.room_placement_completed<=min(self.original_scheduled_arrival,self.actual_arrival)-timedelta(hours=1)
                and 10*sum(i.correctly_in_approved_room_position for i in items)>=9*len(items)
                and self.authorized_room_and_machine_placement_continued_secure and 0<=self.active_room_support_minutes<=10)

    def laundry(self):
        items=[i for i in self.observed_items if i.original_return_textile]
        receipt=self.first_authorized_home_directed_return_receipt
        stored=self.laundry_actually_returned_to_home_storage
        return (len(items)>=8 and receipt is not None and stored is not None and self.actual_arrival is not None
                and self.bought<=self.actual_arrival<=receipt<=stored<=min(receipt+timedelta(hours=48),self.original_home_return+timedelta(hours=72))
                and self.original_return_laundry_and_machine_home_placement_verified
                and all(i.washed_dried_and_stored_at_home for i in items if i.essential_return_textile)
                and 10*sum(i.washed_dried_and_stored_at_home for i in items)>=9*len(items))

    def ready_on_return(self):
        return (self.laundry() and self.actual_home_return is not None
                and self.laundry_actually_returned_to_home_storage<=min(self.original_home_return,self.actual_home_return))


@dataclass(frozen=True)
class Cohort:
    provider: str
    quarter: int
    original_audited_ids: frozenset[str]
    audit: tuple[Trip,...]
    original_population_ids: frozenset[str]
    population: tuple[Trip,...]
    predeclared_routes: frozenset[str]
    independent_ordinary_scope_and_permission_including_wrong_room_and_revocation: bool

    def validate(self):
        for ids,rows in ((self.original_audited_ids,self.audit),(self.original_population_ids,self.population)):
            if len(rows)!=len(ids) or {r.identity for r in rows}!=ids:
                raise ValueError("Retain all eligible original trips and their failures in the fixed ledger.")
            if any(r.bought.year!=2036 or (r.bought.month-1)//3+1!=self.quarter for r in rows):
                raise ValueError("Freeze the original provider-quarter at paid commitment.")
        pop={r.identity:r for r in self.population}
        if any(pop.get(r.identity)!=r for r in self.audit):
            raise ValueError("Audits sample the frozen original paid population.")


def score(cohorts, *, independent_paid_us_providers, cross_border=False):
    cohorts=list(cohorts)
    if (len(independent_paid_us_providers)!=2 or len(cohorts)!=4
            or {(c.provider,c.quarter) for c in cohorts}!={(p,q) for p in independent_paid_us_providers for q in QUARTERS}):
        raise ValueError("Use two independently verified providers and original Q2/Q4 cohorts.")
    for c in cohorts:
        c.validate()
    all_routes=bool(all(c.independent_ordinary_scope_and_permission_including_wrong_room_and_revocation for c in cohorts))

    def qualifies(*gates):
        def combined(r):
            return (not cross_border or r.legal_cross_border_original_corridor_verified) and all(g(r) for g in gates)

        qualified={}
        for c in cohorts:
            audit=c.audit
            groups=[[r for r in audit if r.route==k] for k in c.predeclared_routes]
            if (not all_routes or len(c.predeclared_routes)<2 or len(audit)<200 or len({r.household for r in audit})<80
                    or len({r.origin_region for r in audit})<2 or len({r.destination_region for r in audit})<2
                    or any(len(g)<50 for g in groups) or any(r.route not in c.predeclared_routes for r in audit)):
                return False
            if any(10*sum(fn(r) for r in group)<9*len(group) for group in [audit,*groups] for fn in (*gates,combined)):
                return False
            qualified[c.provider,c.quarter]={r.buyer for r in c.population if combined(r)}
        return all(len(g)>=100 for g in qualified.values()) and all(
            len(set.union(*(g for (_,quarter),g in qualified.items() if quarter==q)))>=1000 for q in QUARTERS)

    booked=(Trip.booking,)
    early=(*booked,Trip.custody)
    packed=(*early,Trip.packing)
    placed=(*packed,Trip.room)
    complete=(*placed,Trip.laundry)
    return dict(booking=qualifies(*booked),early_bag=qualifies(*early),automated_pack=qualifies(*packed),
                early_room=qualifies(*placed),complete=qualifies(*complete),
                from_ordinary_storage=qualifies(*complete,lambda r:r.original_no_human_staging),
                ready_at_both_returns=qualifies(*complete,Trip.ready_on_return),
                automatic_return=qualifies(*complete,lambda r:r.machine_repack_custody_and_home_transfer_verified))
