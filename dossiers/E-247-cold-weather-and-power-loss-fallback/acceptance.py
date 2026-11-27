"""Score independent cold-outage records with original address weights."""

from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True)
class Address:
    original_id: str
    catchment: str
    weight: Fraction
    independently_verified: bool
    egress_and_authorized_reentry: bool
    light_and_hazard_indication: bool
    degraded_status_stop_and_restart: bool
    observed_automatic_local_function: bool
    both_rooms_minimum_c: tuple[float,float] | None
    full_72h_local_bundle_verified: bool

    def passes(self, automatic, heat=False, extended=False):
        return (self.independently_verified and self.egress_and_authorized_reentry and self.light_and_hazard_indication
                and self.degraded_status_stop_and_restart and (not automatic or self.observed_automatic_local_function)
                and (not heat or (self.both_rooms_minimum_c is not None and len(self.both_rooms_minimum_c)==2
                                  and all(t>=18 for t in self.both_rooms_minimum_c)))
                and (not extended or self.full_72h_local_bundle_verified))


@dataclass(frozen=True)
class Help:
    original_id: str
    witnessed: bool
    available_ack_minutes: float | None
    actual_access_minutes: float | None


@dataclass(frozen=True)
class Catchment:
    id: str
    verified_local_hub_status_and_bidirectional_help: bool
    real_hours_at_or_below_minus_7: float
    original_timing_and_access_strata_verified: bool
    original_attempts: tuple[Help,...]

    def passes(self):
        original=self.original_attempts[:20]
        return (bool(self.id) and self.verified_local_hub_status_and_bidirectional_help
                and self.real_hours_at_or_below_minus_7>=6 and self.original_timing_and_access_strata_verified
                and len(original)==20 and unique(self.original_attempts)
                and sum(x.witnessed and x.available_ack_minutes is not None
                        and 0<=x.available_ack_minutes<=15 for x in original)>=18
                and sum(x.witnessed and x.actual_access_minutes is not None
                        and 0<=x.actual_access_minutes<=120 for x in original)>=18)


@dataclass(frozen=True)
class Territory:
    id: str
    independent_operator: str
    neighbors: frozenset[str]
    active_occupied_addresses: int
    six_month_scope_occupied_and_operational_by_cutoff: bool
    original_frame_coverage_and_sampling_verified: bool
    local_operations_no_indispensable_offsite_dispatcher: bool
    safe_scope_and_protection_verified: bool
    grid_only_and_network_only_both_verified: bool
    original_common_clock_reserve_and_24h_joint_cutoff: bool
    extended_72h_bundle_catchment_help_and_resupply_verified: bool
    homes: tuple[Address,...]
    catchments: tuple[Catchment,...]

    def qualifies(self,automatic=True,heat=False,extended=False):
        districts={x.id for x in self.catchments}
        if (not self.id or not self.independent_operator or self.active_occupied_addresses<5000
                or not self.six_month_scope_occupied_and_operational_by_cutoff
                or not self.original_frame_coverage_and_sampling_verified
                or not self.local_operations_no_indispensable_offsite_dispatcher
                or not self.safe_scope_and_protection_verified or not self.grid_only_and_network_only_both_verified
                or not self.original_common_clock_reserve_and_24h_joint_cutoff
                or (extended and not self.extended_72h_bundle_catchment_help_and_resupply_verified)
                or len(districts)<5 or len(districts)!=len(self.catchments)
                or len(self.homes)<100 or not unique(self.homes)
                or any(x.weight<=0 or x.catchment not in districts for x in self.homes)
                or not all(c.passes() for c in self.catchments)):
            return False
        return self.coverage(automatic,heat,extended)>=Fraction(9,10)

    def coverage(self,automatic,heat=False,extended=False):
        total=sum(h.weight for h in self.homes)
        accepted=sum(h.weight for h in self.homes if h.passes(automatic,heat,extended))
        return Fraction(accepted,total) if total else Fraction(0)


def unique(items):
    ids=[x.original_id for x in items]
    return all(ids) and len(ids)==len(set(ids))


def pairs(territories,automatic=True,heat=False,extended=False):
    ids=[t.id for t in territories]
    if len(set(ids))!=len(ids):
        return ()
    selected=[t for t in territories if t.qualifies(automatic,heat,extended)]
    return tuple((a.id,b.id) for a,b in combinations(selected,2)
                 if a.independent_operator!=b.independent_operator
                 and b.id not in a.neighbors and a.id not in b.neighbors
                 and {h.original_id for h in a.homes}.isdisjoint(h.original_id for h in b.homes))


def fixture(n,basic_count=96,auto_count=94,heated_count=91,extended_count=90,assistance_count=19,ack_count=19,active=6200,hubs=5):
    districts=tuple(Catchment(f"hub-{n}-{i}",True,6.7,True,
                              tuple(Help(f"help-{n}-{i}-{j}",True,11 if j<ack_count else 16,
                                         108 if j<assistance_count else None) for j in range(20))) for i in range(hubs))
    homes=tuple(Address(f"audit-{n}-{i}",districts[i%hubs].id,Fraction(1),i<basic_count,True,True,True,i<auto_count,
                        (18.3,18.1) if i<heated_count else (18.2,17.9),i<extended_count) for i in range(100))
    return Territory(f"territory-{n}",f"operator-{n}",frozenset(),active,True,True,True,True,True,True,True,homes,districts)


def self_test():
    a,b=fixture(1),fixture(2)
    assert pairs((a,b)) and pairs((a,b),heat=True) and pairs((a,b),extended=True)
    assert not pairs((a,replace(b,neighbors=frozenset((a.id,)))))
    assert not pairs((a,replace(b,original_common_clock_reserve_and_24h_joint_cutoff=False)))
    assert not pairs((a,fixture(2,assistance_count=17)))
    assert not pairs((a,fixture(2,auto_count=89))) and pairs((a,fixture(2,auto_count=89)),automatic=False)
    assert not pairs((a,fixture(2,heated_count=89)),heat=True)
    heavy=replace(b.homes[-1],weight=Fraction(10))
    assert not pairs((a,replace(b,homes=(*b.homes[:-1],heavy))))
    cold=replace(b.catchments[0],real_hours_at_or_below_minus_7=5.99)
    assert not pairs((a,replace(b,catchments=(cold,*b.catchments[1:]))))


if __name__=="__main__":
    self_test()
