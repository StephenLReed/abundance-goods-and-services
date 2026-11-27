"""Score original optional shower requests, held-out safety and genuine turn allocation."""

from dataclasses import dataclass, replace
from itertools import combinations


@dataclass(frozen=True)
class Request:
    original_id: str
    home: str
    profile: str
    advanced_right: bool
    material_physical_function_or_safe_downgrade_verified: bool
    scope_and_ordinary_routine_verified: bool

    def passes(self):
        return (self.material_physical_function_or_safe_downgrade_verified
                and self.scope_and_ordinary_routine_verified)


@dataclass(frozen=True)
class Crossover:
    home: str
    original_request_in_both_states: bool
    hardware_user_consent_and_supply_unchanged: bool
    entitlement_is_only_relevant_change: bool
    advanced_physical_result_and_safe_downgrade_verified: bool

    def passes(self):
        return (self.original_request_in_both_states and self.hardware_user_consent_and_supply_unchanged
                and self.entitlement_is_only_relevant_change and self.advanced_physical_result_and_safe_downgrade_verified)


@dataclass(frozen=True)
class IndependentQueue:
    eligible_participant_ids: frozenset[str]
    periods_with_observed_grant_and_deferral: frozenset[str]
    later_success_for_deferred_participant: bool
    real_documented_capacity_constraint: bool
    no_bought_priority: bool

    def passes(self):
        return (len(self.eligible_participant_ids)>=12 and len(self.periods_with_observed_grant_and_deferral)>=2
                and self.later_success_for_deferred_participant and self.real_documented_capacity_constraint
                and self.no_bought_priority)


@dataclass(frozen=True)
class Provider:
    service: str
    independent_operator: str
    ordinary_us_homes_by_september_2036: frozenset[str]
    ordinary_days: int
    authorized_material_paid_or_ordinary_tier_policy: bool
    baseline_local_stop_and_valve_independently_verified_both_states: bool
    offline_basic_controls_verified: bool
    original_order_and_held_out_safety_verified: bool
    requests: tuple[Request,...]
    crossovers: tuple[Crossover,...]
    queue: IndependentQueue | None = None

    def common_scope(self):
        ids=[x.original_id for x in self.requests]
        homes=self.ordinary_us_homes_by_september_2036
        if (not self.service or not self.independent_operator or len(homes)<10 or self.ordinary_days<90
                or not self.baseline_local_stop_and_valve_independently_verified_both_states
                or not self.offline_basic_controls_verified or not self.original_order_and_held_out_safety_verified
                or not all(ids) or len(ids)!=len(set(ids))
                or not all(x.home in homes and x.profile for x in self.requests)):
            return False
        return True

    def passes(self):
        if not self.common_scope() or not self.authorized_material_paid_or_ordinary_tier_policy:
            return False
        homes=self.ordinary_us_homes_by_september_2036
        for right in (True,False):
            first=[x for x in self.requests if x.advanced_right==right][:10]
            if len(first)<10 or len({x.profile for x in first})<6 or sum(x.passes() for x in first)<9:
                return False
        complete={x.home for x in self.crossovers if x.home in homes and x.passes()}
        return len(complete)>=2


def pairs(providers, with_queue=False):
    ids=[x.service for x in providers]
    if len(ids)!=len(set(ids)):
        return ()
    observed=[x for x in providers if x.passes()]
    return tuple((a.service,b.service) for a,b in combinations(observed,2)
                 if a.independent_operator!=b.independent_operator
                 and (not with_queue or any(x.queue and x.queue.passes() for x in (a,b))))



@dataclass(frozen=True)
class Permanent:
    provider: Provider
    equivalent_physical_function_after_plan_ends: bool
    period_results: tuple[tuple[bool,...],...]

    def passes(self):
        return (self.provider.common_scope() and self.equivalent_physical_function_after_plan_ends
                and len(self.period_results)==2 and all(
                    len(period)>=10 and sum(period[:10])>=9 for period in self.period_results))


def permanent_pairs(programs):
    candidates=[x.provider for x in programs if x.passes()]
    return tuple((a.service,b.service) for a,b in combinations(candidates,2)
                 if a.service!=b.service and a.independent_operator!=b.independent_operator)

def fixture(name,good_advanced=9,good_downgraded=9,capacity=True):
    homes=tuple(f"{name}-home-{i}" for i in range(10))
    events=tuple(Request(f"{name}-{right}-{i}",home,f"{name}-profile-{i}",right,i<good,True)
                 for right,good in ((True,good_advanced),(False,good_downgraded))
                 for i,home in enumerate(homes))
    cross=tuple(Crossover(home,True,True,True,True) for home in homes[:2])
    queue=IndependentQueue(frozenset(str(i) for i in range(12)),frozenset(("window-1","window-2")),True,capacity,True)
    return Provider(name,name,frozenset(homes),90,True,True,True,True,events,cross,queue)


def self_test():
    a,b=(fixture(name) for name in ("A","B"))
    assert pairs((a,b),with_queue=True)
    assert not pairs((a,fixture("B",good_downgraded=8)))
    assert not pairs((a,replace(b,offline_basic_controls_verified=False)))
    assert not pairs((a,replace(b,independent_operator=a.independent_operator)))
    assert not pairs((a,replace(b,crossovers=(b.crossovers[0],b.crossovers[0]))))
    assert pairs((fixture("A",capacity=False),fixture("B",capacity=False)))
    assert not pairs((fixture("A",capacity=False),fixture("B",capacity=False)),with_queue=True)
    oa,ob=(Permanent(p,True,((True,)*10,)*2) for p in (a,b))
    assert permanent_pairs((oa,ob))
    assert not permanent_pairs((oa,replace(ob,equivalent_physical_function_after_plan_ends=False)))


if __name__=="__main__":
    self_test()
